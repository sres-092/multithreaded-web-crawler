# Multithreaded Web Crawler + Search Indexer

A concurrent web crawler and keyword search engine, built from scratch in
Python. A thread pool crawls pages in parallel, deduplicates URLs race-free,
stores pages and an inverted index in SQLite, and answers ranked keyword
searches.

Built to demonstrate: thread-pool concurrency and synchronization, the
producer/consumer pattern, an inverted index, SQLite persistence, dependency
injection for testability, and an honest single-vs-multithreaded benchmark.

## Features

- Crawl from one or more **seed URLs** with a **thread pool**
- **Race-free URL dedup** via a lock-guarded visited set
- **`max_depth` and `max_pages`** limits; **same-domain** scoping by default
- Extract **title, visible text, and links** (BeautifulSoup)
- Store pages + an **inverted index** in **SQLite**
- **Ranked keyword search** (by terms matched, then frequency)
- **Benchmark**: single-threaded vs multithreaded crawl
- **Injectable fetcher** → the whole test suite runs offline (33 tests)
- Optional **`robots.txt`** support

## Setup

```bash
git clone <your-repo-url>
cd web-crawler
pip install -r requirements.txt
```

## Run the tests

```bash
pytest -v
```

All 33 tests should pass — and they run with **no network access** (the
fetcher is faked), so they're fast and deterministic.

## Try it

Crawl a site into a SQLite database, then search it:

```bash
# crawl (stays on the seed's domain by default)
python -m src.cli crawl https://example.com --db crawl.db \
    --max-depth 2 --max-pages 50 --workers 8

# search the crawled index
python -m src.cli search "your query here" --db crawl.db
```

Search output is ranked — pages matching more of your query terms come first:

```
1. Some Page Title
   https://example.com/some/page
   matched 2 term(s), score 5
```

## Benchmark

Single-threaded vs multithreaded crawl of a generated **local** site (so it
needs no internet, and the timing reflects real sockets):

```bash
python -m benchmarks.benchmark --pages 150 --delay 0.05 --workers 25
```

Example output (**your numbers will differ — report your own**):

```
single-threaded : 150 pages in   7.98s  ( 18.8 pages/sec)
25-thread pool  : 150 pages in   1.52s  ( 98.8 pages/sec)

speedup: 5.3x with 25 workers
```

**Why threading wins here:** crawling is I/O-bound — workers spend almost all
their time waiting on the network, and CPython releases the GIL during
blocking I/O, so other workers run meanwhile. (In a CPU-bound task the GIL
would serialize them — see `docs/interview-prep.md` for the full contrast.)
The speedup is sublinear because HTML parsing is CPU work that stays serial
(Amdahl's law).

## Architecture

```
 cli.py ──► crawler.py ──► fetcher.py   (HTTP, injectable -> fake in tests)
              │      │  └──► parser.py   (title, text, links)
              │      └─────► storage.py ──► indexer.py (tokenize)
              ▼                  ▼
        thread pool         SQLite (pages + inverted index)

  frontier:  queue.Queue          (thread-safe; producer/consumer)
  visited :  set + Lock           (atomic check-and-add -> no dup crawls)
  storage :  SQLite + Lock        (single-writer safety)
```

| Concern               | Choice                              |
|-----------------------|-------------------------------------|
| URL frontier          | `queue.Queue` (already thread-safe) |
| Dedup / visited set   | `set` guarded by a `Lock`           |
| Page + index storage  | SQLite (`pages`, `postings` tables) |
| Tokenization          | shared by indexing and search       |
| Ranking               | terms matched, then term frequency  |

See [`docs/architecture.md`](docs/architecture.md) for the full design and
[`docs/interview-prep.md`](docs/interview-prep.md) for a Q&A bank + common bugs.

### Key design decisions (short version)

- **Inject the fetcher** so the crawler is testable offline — the single most
  useful decision in the project.
- **Visited check-and-add under one lock** — splitting them reintroduces the
  classic check-then-act race (two workers crawl the same page).
- **`queue.Queue` for the frontier** — thread-safe already, with `join()` for
  clean shutdown; no manual locking or sentinel values.
- **Reserve the `max_pages` slot at schedule time** — keeps dedupe race-free
  (the tradeoff: a failed fetch still uses its slot).
- **Same tokenizer for documents and queries** — or they wouldn't match.
- **SQLite with one write lock** — simple and durable; funnel-to-one-DB-thread
  is the scaling step.

## Project layout

```
web-crawler/
├── src/
│   ├── fetcher.py       # HTTP fetch (injectable) + optional robots.txt
│   ├── parser.py        # extract title/text/links, normalize URLs
│   ├── indexer.py       # tokenize text into terms
│   ├── storage.py       # SQLite: pages + inverted index + search
│   ├── crawler.py       # thread-pool crawl orchestration (the core)
│   └── cli.py           # crawl / search commands
├── tests/               # 33 tests across 5 files (all offline)
├── benchmarks/
│   ├── local_site.py    # generated local site to crawl
│   └── benchmark.py     # single vs multithreaded timing
├── docs/
│   ├── architecture.md
│   ├── interview-prep.md
│   └── resume-and-checklist.md
├── conftest.py          # FakeFetcher + fixtures
└── requirements.txt
```

## Roadmap

- [x] Thread-pool crawler with race-free dedup
- [x] depth/page limits + same-domain scoping
- [x] SQLite storage + inverted index + ranked search
- [x] single vs multithreaded benchmark
- [x] injectable fetcher + offline test suite
- [ ] TF-IDF / BM25 ranking
- [ ] `asyncio` + `aiohttp` version (more concurrency per thread)
- [ ] stemming; `robots.txt` on by default
- [ ] FastAPI search endpoint
