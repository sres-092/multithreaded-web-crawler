"""
The crawler: a thread pool of workers draining a shared URL frontier.

Concurrency model
-----------------
                         seeds
                           │
                           ▼
                  queue.Queue  ◄───────────────┐  new links
                  (the frontier)                │  (depth+1)
                     │   │   │                   │
              ┌──────┘   │   └──────┐            │
              ▼          ▼          ▼            │
          worker 1   worker 2   worker N ────────┘
              │ fetch + parse + store
              ▼
        shared visited set (guarded by a lock)
        SQLite storage      (guarded by its own lock)

Three pieces of shared state, three different synchronization choices:

1. The URL frontier -> queue.Queue. It's already thread-safe (internally
   locked), and gives me producer/consumer hand-off plus join() for free.
   No manual locking needed.

2. The visited set -> a plain set guarded by a Lock. The critical part is
   that "have I seen this URL?" and "mark it seen" must be ONE atomic step.
   If they weren't, two workers could both check "not visited", both add it,
   and both crawl the same page -- the classic check-then-act race.

3. SQLite -> guarded inside Storage by its own lock.

Shutdown
--------
Workers block on the queue with a short timeout and loop. The main thread
calls queue.join(), which returns only once every enqueued URL has been
processed (task_done called for each). Then it sets a stop Event; workers
see it on their next loop and exit. No sentinel values needed.
"""

import queue
import threading

from src.parser import parse_page, normalize_url, host_of


class Crawler:
    def __init__(self, fetcher, storage, max_depth=2, max_pages=50,
                 num_workers=4, same_domain=True):
        self.fetcher = fetcher
        self.storage = storage
        self.max_depth = max_depth
        self.max_pages = max_pages
        self.num_workers = num_workers
        self.same_domain = same_domain

        self._queue = queue.Queue()
        self._visited = set()
        self._visited_lock = threading.Lock()
        self._pages_crawled = 0
        self._count_lock = threading.Lock()
        self._stop = threading.Event()
        self._allowed_hosts = set()

    def crawl(self, seeds):
        """Crawl from the seed URLs. Returns the number of pages stored."""
        norm_seeds = [normalize_url(s) for s in seeds]
        self._allowed_hosts = {host_of(s) for s in norm_seeds}
        for url in norm_seeds:
            self._try_enqueue(url, 0)

        workers = [
            threading.Thread(target=self._worker, daemon=True)
            for _ in range(self.num_workers)
        ]
        for w in workers:
            w.start()

        self._queue.join()      # block until the frontier is fully drained
        self._stop.set()        # signal workers to leave their loops
        for w in workers:
            w.join(timeout=1.0)
        return self._pages_crawled

    def _try_enqueue(self, url, depth):
        """
        Normalize, then atomically dedupe + budget-check + reserve.
        Returns True if the URL was newly scheduled.

        The visited slot is reserved here (at schedule time), so max_pages
        bounds how many distinct URLs we *attempt*. A failed fetch still
        consumes its slot -- a deliberate, documented tradeoff that keeps the
        dedupe check race-free.
        """
        url = normalize_url(url)
        if depth > self.max_depth:
            return False
        with self._visited_lock:
            if url in self._visited:
                return False
            if len(self._visited) >= self.max_pages:
                return False
            self._visited.add(url)
        self._queue.put((url, depth))
        return True

    def _worker(self):
        while not self._stop.is_set():
            try:
                # Short timeout: lets a worker re-check the stop flag promptly
                # and not idle long when the frontier briefly empties between
                # BFS waves while other workers are still producing links.
                url, depth = self._queue.get(timeout=0.05)
            except queue.Empty:
                continue           # nothing right now -> re-check stop flag
            try:
                self._process(url, depth)
            finally:
                self._queue.task_done()   # ALWAYS, or queue.join() hangs

    def _process(self, url, depth):
        try:
            status, html = self.fetcher.fetch(url)
        except Exception:
            return                 # defensive: never let a worker die
        if status != 200 or not html:
            return

        title, text, links = parse_page(url, html)
        if self.storage.save_page(url, title, text, depth) is not None:
            with self._count_lock:
                self._pages_crawled += 1

        if depth < self.max_depth:
            for link in links:
                if self.same_domain and host_of(link) not in self._allowed_hosts:
                    continue
                self._try_enqueue(link, depth + 1)
