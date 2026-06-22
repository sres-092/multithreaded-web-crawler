"""
End-to-end: crawl the fake sample site, then search the resulting index.
Ties the whole pipeline together (fetch -> parse -> index -> search).
"""

from src.crawler import Crawler


def test_crawl_then_search(fake_fetcher, storage):
    crawler = Crawler(fake_fetcher, storage, max_depth=3, max_pages=50,
                      num_workers=4)
    crawler.crawl(["http://test.local/a"])

    # "indexing" appears on /b and /c -> both should match
    results = storage.search("indexing")
    urls = {r["url"] for r in results}
    assert "http://test.local/b" in urls
    assert "http://test.local/c" in urls


def test_search_ranking_across_crawled_pages(fake_fetcher, storage):
    crawler = Crawler(fake_fetcher, storage, max_depth=3, max_pages=50,
                      num_workers=2)
    crawler.crawl(["http://test.local/a"])

    # /a is the only page mentioning both "concurrency" and "threads"
    results = storage.search("concurrency threads")
    assert results
    assert results[0]["url"] == "http://test.local/a"


def test_databases_term_matches_multiple_pages(fake_fetcher, storage):
    crawler = Crawler(fake_fetcher, storage, max_depth=3, max_pages=50,
                      num_workers=4)
    crawler.crawl(["http://test.local/a"])

    # "databases" appears on /b and /d
    results = storage.search("databases")
    urls = {r["url"] for r in results}
    assert urls == {"http://test.local/b", "http://test.local/d"}
