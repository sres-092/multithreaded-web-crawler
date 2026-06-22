# Interview prep

Likely questions, answered against the actual code. Practice saying these out
loud. The concurrency questions are where this project earns its keep.

---

## Concurrency & synchronization

**Q: Walk me through how the crawler uses threads.**
A fixed pool of worker threads share one URL frontier (a `queue.Queue`). Each
worker loops: pull a `(url, depth)`, fetch it, parse it, store it, and offer
any new links back to the frontier. The main thread seeds the queue, then
blocks on `queue.join()` until the frontier is exhausted, then signals workers
to stop.

**Q: What shared state is there, and how do you protect each piece?**
Three things. The frontier is a `queue.Queue`, which is thread-safe on its own
— no manual lock. The visited set is a plain `set` guarded by a `Lock`,
because the check-and-add must be atomic. SQLite is guarded by a lock inside
the storage layer. I matched the mechanism to each case rather than wrapping
everything in one global lock.

**Q: Why does the visited set need a lock — isn't a set thread-safe?**
Individual set operations are atomic, but my operation is two steps: check "is
this URL in the set?" then "add it." Without a lock, two workers can both pass
the check before either adds, so both crawl the same page. The lock makes
check-and-add a single atomic step. This is the classic check-then-act race.

**Q: How do the workers know when to stop?**
`queue.join()` blocks until `task_done()` has been called for every URL that
was put on the queue, which means the whole frontier is drained. Then the main
thread sets a stop `Event`. Workers use `get(timeout=...)`, so on their next
loop they see the event and exit. I deliberately avoided sentinel "poison
pill" values — the `Event` plus `join()` is cleaner.

**Q: Why a thread pool and not a new thread per URL?**
A fixed pool bounds resource use — a site with 100k links can't spawn 100k
threads. The pool size is the concurrency knob.

**Q: Threading in Python with the GIL — does it even help?**
Here, yes, a lot — I measured ~5x. Crawling is I/O-bound: workers spend almost
all their time blocked on network reads, and CPython releases the GIL during
blocking I/O, so other threads run meanwhile. That's the opposite of a
CPU-bound task, where the GIL would serialize the threads. The speedup is
sublinear because parsing is CPU work that stays under the GIL (Amdahl's law).

**Q: Why isn't the speedup linear (Nx for N workers)?**
Amdahl's law. Part of the work is serial: HTML parsing is GIL-bound CPU, the
BFS frontier ramps up from one URL before it can go wide, and DB writes are
serialized. Those serial fractions cap the achievable speedup regardless of
worker count.

---

## Data structures & search

**Q: What's an inverted index and how is yours stored?**
It maps a term to the list of documents containing it — the inverse of a
document-to-words mapping. Mine is a `postings(term, page_id, freq)` table
with an index on `term`, so a search is a fast lookup of rows for the query's
terms instead of scanning every page.

**Q: How does search ranking work?**
I tokenize the query the same way I tokenized pages, look up postings for each
term, group by page, and order by the number of distinct query terms matched,
then by total term frequency. So a page hitting more of the query ranks above
one hitting fewer. TF-IDF or BM25 would improve it by down-weighting common
terms.

**Q: Why tokenize queries and documents with the same function?**
So they match. If indexing lowercased but search didn't, "Python" in a query
would never find the indexed "python." Sharing one `tokenize` guarantees they
agree.

**Q: Why store frequency in the postings table?**
For ranking. Knowing a term appears five times on a page versus once lets me
rank the denser page higher on ties. Without it I'd only know presence/absence.

---

## Crawling correctness

**Q: How do you avoid crawling the same page twice?**
The normalized URL goes in the visited set under the lock before it's
scheduled. Normalization (lowercase host, drop fragment, ensure a path) means
`http://x.com`, `http://X.com/`, and `http://x.com/#top` all collapse to one
entry.

**Q: How do you bound the crawl?**
Two limits. `max_depth` stops following links past a number of hops from the
seed. `max_pages` caps distinct URLs scheduled — checked under the same lock
as the visited add, so the budget is enforced atomically.

**Q: What happens on a dead link or a fetch error?**
The fetcher returns a non-200 status (or `(0, "")` on an exception) and the
worker just skips it — one bad page never crashes a worker, because `_process`
swallows exceptions defensively. The URL still consumed its `max_pages` slot,
since I reserve the slot at schedule time to keep the dedupe check race-free.

**Q: Why keep the crawl to one domain by default?**
Otherwise one outbound link could pull the crawler onto the whole internet.
`same_domain` restricts discovered links to the seed's host; it's a flag you
can turn off.

---

## Design & testing

**Q: How do you test a web crawler without hitting the internet?**
I inject the fetcher. The crawler depends only on a `.fetch(url)` interface, so
tests pass a `FakeFetcher` that serves HTML from an in-memory dict. The whole
test suite runs offline and deterministically — no network flakiness, and I
can build a fake site with a cycle to test dedup. For the benchmark I spin up a
real local HTTP server so the timing reflects real sockets.

**Q: Why SQLite instead of just keeping it in memory?**
Persistence — you crawl once and search many times later. SQLite gives durable
storage and an indexed query for search with zero setup (no server). The
tradeoff is the single-writer lock; a heavier workload would want Postgres or a
dedicated index like Elasticsearch.

**Q: If you had more time?**
An `asyncio`/`aiohttp` version (far more concurrency per thread for an I/O-bound
task), TF-IDF ranking, stemming, and `robots.txt` on by default.

---

## Common bugs & how to debug them

**`queue.join()` hangs forever.**
Almost always a missing `task_done()`. Every `get()` must be paired with a
`task_done()`, even when processing the item raises — that's why the call is in
a `finally`. If you `continue` past a `get()` without `task_done()`, the
unfinished count never hits zero and `join()` blocks.

**The same page gets crawled twice.**
The check-and-add wasn't atomic. Confirm both the `in` check and the `.add()`
happen inside the same `with self._visited_lock:` block. Splitting them
reintroduces the race.

**Workers exit immediately and nothing gets crawled.**
Usually the stop event is set too early, or the seeds were never enqueued.
Check that seeding happens before the workers start consuming and that
`max_depth`/`max_pages` aren't zero by accident.

**Search returns nothing for words you know are on the page.**
Tokenization mismatch (e.g., the query keeps punctuation the index stripped),
or the term is a stopword. Tokenize the query by hand and compare to what's in
the `postings` table.

**Relative links don't get followed.**
`urljoin(base_url, href)` needs the *real* base URL of the page, and the base
must end correctly (a trailing slash matters: `urljoin("http://x/docs",
"a")` → `http://x/a`, but `.../docs/` → `.../docs/a`). Print the resolved
absolute URLs.

**Multithreaded crawl is no faster than single-threaded.**
Either the workload is too small (fixed overhead dominates — raise pages or
per-request latency), or the connection pool is throttling concurrent requests
(size `pool_maxsize` to the worker count), or the bottleneck genuinely is CPU
(parsing), not I/O.

**`requests` can't reach `127.0.0.1` in CI / behind a proxy.**
`requests` honors `HTTP_PROXY`/`HTTPS_PROXY` env vars and routes localhost
through the proxy. Set `trust_env=False` (or `NO_PROXY`) to bypass it — that's
the `bypass_proxy` flag on the fetcher.
