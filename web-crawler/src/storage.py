"""
SQLite storage: crawled pages + an inverted index, plus search.

Schema
------
pages    : one row per crawled page (url is UNIQUE)
postings : the inverted index -- one row per (term, page) with a frequency
           count. An index on `term` makes search a fast lookup.

Threading
---------
SQLite connections are not safe to share across threads by default. We open
with check_same_thread=False and serialize EVERY access with a lock. SQLite
already serializes writers internally; the lock makes the Python-side access
safe too. A more scalable design funnels all writes through one dedicated DB
thread via a queue -- noted as the next step.
"""

import sqlite3
import threading
import time
from collections import Counter

from src.indexer import tokenize


SCHEMA = """
CREATE TABLE IF NOT EXISTS pages (
    id         INTEGER PRIMARY KEY,
    url        TEXT UNIQUE NOT NULL,
    title      TEXT,
    text       TEXT,
    depth      INTEGER,
    fetched_at REAL
);
CREATE TABLE IF NOT EXISTS postings (
    term    TEXT NOT NULL,
    page_id INTEGER NOT NULL,
    freq    INTEGER NOT NULL,
    FOREIGN KEY (page_id) REFERENCES pages(id)
);
CREATE INDEX IF NOT EXISTS idx_postings_term ON postings(term);
"""


class Storage:
    def __init__(self, path=":memory:"):
        # check_same_thread=False: we guard access with our own lock instead.
        self._conn = sqlite3.connect(path, check_same_thread=False)
        self._lock = threading.Lock()
        with self._lock:
            self._conn.executescript(SCHEMA)
            self._conn.commit()

    def save_page(self, url, title, text, depth):
        """
        Store a page and index its terms. Returns the new page id, or None
        if the url was already stored (the UNIQUE constraint is a safety net
        in case two workers race past the visited set).

        Tokenization happens BEFORE taking the lock to keep the critical
        section short -- only the DB writes are serialized.
        """
        freqs = Counter(tokenize(f"{title} {text}"))
        with self._lock:
            cur = self._conn.cursor()
            try:
                cur.execute(
                    "INSERT INTO pages (url, title, text, depth, fetched_at) "
                    "VALUES (?, ?, ?, ?, ?)",
                    (url, title, text, depth, time.time()),
                )
            except sqlite3.IntegrityError:
                return None  # duplicate url -> already indexed
            page_id = cur.lastrowid
            if freqs:
                cur.executemany(
                    "INSERT INTO postings (term, page_id, freq) VALUES (?, ?, ?)",
                    [(term, page_id, f) for term, f in freqs.items()],
                )
            self._conn.commit()
            return page_id

    def search(self, query, limit=10):
        """
        Rank pages by how well they match the query.

        Ordering: pages matching MORE distinct query terms rank first; ties
        broken by total term frequency. This is a simple but sensible signal
        -- TF-IDF / BM25 would weight rare terms higher (noted as upgrade).
        """
        terms = tokenize(query)
        if not terms:
            return []
        placeholders = ",".join("?" * len(terms))
        sql = f"""
            SELECT p.url, p.title,
                   COUNT(DISTINCT po.term) AS matched,
                   SUM(po.freq)            AS score
            FROM postings po
            JOIN pages p ON p.id = po.page_id
            WHERE po.term IN ({placeholders})
            GROUP BY po.page_id
            ORDER BY matched DESC, score DESC
            LIMIT ?
        """
        with self._lock:
            rows = self._conn.execute(sql, (*terms, limit)).fetchall()
        return [
            {"url": r[0], "title": r[1], "matched": r[2], "score": r[3]}
            for r in rows
        ]

    def page_count(self):
        with self._lock:
            return self._conn.execute("SELECT COUNT(*) FROM pages").fetchone()[0]

    def close(self):
        with self._lock:
            self._conn.close()
