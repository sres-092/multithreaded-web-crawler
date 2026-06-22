# Architecture

How the crawler is built and *why*. If you can talk through this doc, you can
defend the project.

## Components

```
 cli.py ──► crawler.py ──► fetcher.py   (HTTP, injectable)
              │      │  └──► parser.py   (title, text, links)
              │      └─────► storage.py ──► indexer.py (tokenize)
              │                  │
              ▼                  ▼
        thread pool         SQLite (pages + postings)
```

| File          | Responsibility                                             |
|---------------|------------------------------------------------------------|
| `fetcher.py`  | Fetch a URL -> (status, html). Injectable; fake in tests.  |
| `parser.py`   | Extract title, visible text, absolute links; normalize URLs|
| `indexer.py`  | Tokenize text into terms (lowercase, split, drop stopwords)|
| `storage.py`  | SQLite: store pages, build inverted index, run search      |
| `crawler.py`  | Thread pool draining a URL frontier (the orchestration)    |
| `cli.py`      | `crawl` and `search` subcommands                           |

## The pipeline (one page)

1. A worker pulls `(url, depth)` off the frontier queue.
2. `fetcher.fetch(url)` returns `(status, html)`.
3. `parser.parse_page` extracts title, text, and absolute links.
4. `storage.save_page` tokenizes the text and writes the page row plus one
   `postings` row per distinct term (the inverted index).
5. If `depth < max_depth`, each discovered link is normalized and offered to
   the frontier — but only scheduled if it passes the visited check and the
   page budget.

## Concurrency — three shared things, three choices

This is the heart of the project.

**1. The URL frontier → `queue.Queue`.**
It's already thread-safe internally, and gives producer/consumer hand-off
plus `join()` for free. No manual locking. Workers `get()` with a short
timeout so they can also notice the stop signal.

**2. The visited set → a `set` guarded by a `Lock`.**
The check ("seen this URL?") and the mark ("now mark it seen") must be **one
atomic step**. Otherwise two workers both check "not seen", both add it, and
both crawl the same page — the classic check-then-act race. The lock makes
check-and-add atomic. The slot is reserved at *schedule* time, so `max_pages`
bounds distinct URLs attempted.

**3. SQLite → a `Lock` inside `Storage`.**
SQLite connections aren't safe to share across threads by default. The
connection is opened with `check_same_thread=False` and every access goes
through a lock. SQLite serializes writers anyway; the lock covers the
Python-side access.

## Shutdown

Workers loop on `queue.get(timeout=...)`. The main thread calls
`queue.join()`, which returns only once every scheduled URL has had
`task_done()` called. Then it sets a stop `Event`; workers see it on the next
loop and exit. No sentinel values, no busy-waiting on a flag.

## Why threading actually helps here (and barely did in the cache)

Crawling is **I/O-bound** — workers spend nearly all their time waiting on the
network. CPython releases the GIL during blocking socket reads, so while one
thread waits, others run. That's real overlap and real speedup.

The cache project was **CPU-bound** (pointer manipulation under the GIL), so
threads there mostly serialized. Same language, opposite result, because the
bottleneck is different. The measured speedup here is sublinear (not Nx for N
workers) because of Amdahl's law: parsing is GIL-bound CPU work and the BFS
frontier has ramp-up, so a fraction of the work stays serial.

## Storage & search

- **`pages`**: one row per page, `url` UNIQUE (a safety net against a racing
  duplicate sneaking past the visited set).
- **`postings`**: the inverted index — `(term, page_id, freq)` with an index
  on `term`, so looking up everything containing a term is fast.
- **Ranking**: pages matching more *distinct* query terms rank first; ties
  broken by total term frequency. Simple and sensible. TF-IDF / BM25 (weight
  rare terms higher) is the upgrade path.

## Known limitations / next steps

- One coarse SQLite lock → funnel writes through a single DB thread via a
  queue, or use WAL mode for file-backed DBs.
- TF-only ranking → TF-IDF or BM25.
- No stemming → "run"/"running" are different terms; add a stemmer.
- Synchronous fetch per worker → an `asyncio` + `aiohttp` version would handle
  far more concurrency per thread.
- `robots.txt` is optional/off by default → on for real-world crawling.
- Failed fetches still consume a `max_pages` slot (documented tradeoff of
  reserving at schedule time to keep dedupe race-free).
