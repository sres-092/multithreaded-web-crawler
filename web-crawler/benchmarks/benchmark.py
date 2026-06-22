"""
Benchmark: single-threaded vs multithreaded crawl of the same local site.

Why threading helps HERE (and didn't much in the cache project):
crawling is I/O-bound -- workers spend almost all their time waiting on the
network. While one thread waits on a socket read, CPython releases the GIL, so
other threads make progress. The cache was CPU-bound (pointer ops under the
GIL), so threads there mostly serialized. Same language, opposite outcome --
because the bottleneck is different.

Usage:
    python -m benchmarks.benchmark
    python -m benchmarks.benchmark --pages 200 --delay 0.02 --workers 16
"""

import argparse
import os
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from benchmarks.local_site import start_local_site
from src.crawler import Crawler
from src.fetcher import HttpFetcher
from src.storage import Storage


def run_crawl(base_url, max_pages, workers):
    # bypass_proxy=True so requests ignores any HTTP_PROXY env var for localhost.
    # pool_maxsize=workers so the connection pool doesn't throttle parallelism.
    fetcher = HttpFetcher(timeout=10, bypass_proxy=True, pool_maxsize=workers)
    storage = Storage(":memory:")
    crawler = Crawler(fetcher, storage, max_depth=10, max_pages=max_pages,
                      num_workers=workers, same_domain=True)
    start = time.perf_counter()
    n = crawler.crawl([base_url])
    elapsed = time.perf_counter() - start
    storage.close()
    return n, elapsed


def main():
    p = argparse.ArgumentParser(description="single vs multithreaded crawl")
    p.add_argument("--pages", type=int, default=100, help="pages on the site")
    p.add_argument("--delay", type=float, default=0.02,
                   help="simulated latency per request (seconds)")
    p.add_argument("--workers", type=int, default=10,
                   help="worker threads for the multithreaded run")
    args = p.parse_args()

    base_url, server = start_local_site(num_pages=args.pages, delay=args.delay)
    time.sleep(0.2)
    print(f"local site: {args.pages} pages, {args.delay*1000:.0f}ms latency/request\n")

    try:
        n1, t1 = run_crawl(base_url, args.pages, workers=1)
        print(f"single-threaded : {n1:3d} pages in {t1:6.2f}s  "
              f"({n1/t1:6.1f} pages/sec)")

        nw, tw = run_crawl(base_url, args.pages, workers=args.workers)
        print(f"{args.workers}-thread pool   : {nw:3d} pages in {tw:6.2f}s  "
              f"({nw/tw:6.1f} pages/sec)")

        if tw > 0:
            print(f"\nspeedup: {t1/tw:.1f}x with {args.workers} workers")
    finally:
        server.shutdown()


if __name__ == "__main__":
    main()
