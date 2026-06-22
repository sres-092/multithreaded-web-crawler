# Resume bullets & GitHub checklist

## Resume bullets

Pick 2–3. **Replace the speedup number with what YOU measure** by running
`python -m benchmarks.benchmark` on your machine.

Concise:

- Built a multithreaded web crawler and search engine in Python: a thread pool
  drains a shared URL frontier (`queue.Queue`), with a lock-guarded visited set
  for race-free deduplication and depth/page-bounded crawling.

- Designed an inverted index over crawled pages in SQLite (term → postings with
  frequency) and a ranked keyword search; measured a ~5x crawl speedup from
  multithreading on the I/O-bound workload vs single-threaded.

- Made the crawler fully testable offline by injecting the HTTP fetcher, with a
  fake fetcher for deterministic unit tests and a local HTTP server for
  realistic benchmarking (33 tests).

Fuller:

- **Multithreaded web crawler + search (Python).** Thread-pool crawler over a
  `queue.Queue` frontier with a lock-guarded visited set (race-free dedup),
  `max_depth`/`max_pages` limits, and same-domain scoping. Extracts title/text/
  links (BeautifulSoup), builds an inverted index in SQLite, and serves ranked
  keyword search. Fetcher is dependency-injected for offline testing; 33 unit +
  integration tests. Benchmarked ~5x speedup (multithreaded vs single-threaded)
  on the I/O-bound workload.

## What to be ready to defend

- "race-free dedup" → `crawler.py` `_try_enqueue` (check + add under one lock)
- "thread pool / frontier" → `crawler.py` `crawl`, `_worker`
- "inverted index" → `storage.py` `postings` table + `save_page`
- "ranked search" → `storage.py` `search`
- "injected fetcher / offline tests" → `fetcher.py` + `conftest.py` FakeFetcher
- "~5x speedup" → `benchmarks/benchmark.py` (run it, use YOUR number)
- "33 tests" → `tests/` (run `pytest -q` to confirm the count)

Never claim a number you didn't measure or a feature the repo doesn't have.

## The standout talking point

You now have two projects with threads and opposite outcomes:
- **Cache** (Project 1): CPU-bound, so the GIL serialized threads → a lock was
  for *correctness*, not speed.
- **Crawler** (this one): I/O-bound, so threads overlap network waits → real
  ~5x speedup.

Being able to explain *why the same tool behaved differently* shows you
understand the GIL, not just memorized "Python threads are slow." Interviewers
notice this.

## GitHub repo checklist

- [ ] `pytest -v` passes on a clean clone (33 tests)
- [ ] `README.md` renders correctly on GitHub
- [ ] `.gitignore` keeps out `__pycache__/`, `*.db`, `.pytest_cache/`
- [ ] No stray `crawl.db` committed
- [ ] Repo description set (e.g. "Multithreaded web crawler + inverted-index
      search in Python")
- [ ] Topics: `python`, `web-crawler`, `multithreading`, `concurrency`,
      `inverted-index`, `search-engine`, `sqlite`
- [ ] `requirements.txt` present (requests, beautifulsoup4, pytest)
- [ ] Meaningful commit messages
- [ ] (Optional) GitHub Actions workflow running `pytest`

## Suggested commit sequence (if starting fresh)

```
git init
git add .
git commit -m "Crawler core: thread-pool frontier + lock-guarded visited set"
git commit -m "Add SQLite storage, inverted index, and ranked search"
git commit -m "Add benchmark (single vs multithreaded), docs, and tests"
```
