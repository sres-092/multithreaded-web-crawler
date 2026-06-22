"""
Command-line interface.

    # crawl a site into a SQLite db
    python -m src.cli crawl https://example.com --db crawl.db \
        --max-depth 2 --max-pages 50 --workers 8

    # search the crawled index
    python -m src.cli search "your query here" --db crawl.db
"""

import argparse
import os
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from src.crawler import Crawler
from src.fetcher import HttpFetcher
from src.storage import Storage


def cmd_crawl(args):
    fetcher = HttpFetcher(
        timeout=args.timeout,
        respect_robots=args.respect_robots,
        pool_maxsize=args.workers,
    )
    storage = Storage(args.db)
    crawler = Crawler(
        fetcher=fetcher,
        storage=storage,
        max_depth=args.max_depth,
        max_pages=args.max_pages,
        num_workers=args.workers,
        same_domain=not args.allow_offsite,
    )
    print(f"crawling {args.seeds} (depth<={args.max_depth}, "
          f"max_pages={args.max_pages}, workers={args.workers})...")
    start = time.perf_counter()
    n = crawler.crawl(args.seeds)
    elapsed = time.perf_counter() - start
    print(f"done: stored {n} pages in {elapsed:.2f}s -> {args.db}")
    storage.close()


def cmd_search(args):
    storage = Storage(args.db)
    results = storage.search(args.query, limit=args.limit)
    if not results:
        print("no results")
    else:
        for i, r in enumerate(results, 1):
            title = r["title"] or "(no title)"
            print(f"{i}. {title}")
            print(f"   {r['url']}")
            print(f"   matched {r['matched']} term(s), score {r['score']}")
    storage.close()


def main():
    p = argparse.ArgumentParser(description="multithreaded web crawler + search")
    sub = p.add_subparsers(dest="command", required=True)

    c = sub.add_parser("crawl", help="crawl one or more seed URLs")
    c.add_argument("seeds", nargs="+", help="seed URL(s)")
    c.add_argument("--db", default="crawl.db")
    c.add_argument("--max-depth", type=int, default=2)
    c.add_argument("--max-pages", type=int, default=50)
    c.add_argument("--workers", type=int, default=8)
    c.add_argument("--timeout", type=float, default=5.0)
    c.add_argument("--respect-robots", action="store_true")
    c.add_argument("--allow-offsite", action="store_true",
                   help="follow links to other domains (default: same domain)")
    c.set_defaults(func=cmd_crawl)

    s = sub.add_parser("search", help="search the crawled index")
    s.add_argument("query")
    s.add_argument("--db", default="crawl.db")
    s.add_argument("--limit", type=int, default=10)
    s.set_defaults(func=cmd_search)

    args = p.parse_args()
    args.func(args)


if __name__ == "__main__":
    main()
