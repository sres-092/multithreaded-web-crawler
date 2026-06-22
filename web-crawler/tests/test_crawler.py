from src.crawler import Crawler


def test_crawls_all_reachable_pages(fake_fetcher, storage):
    crawler = Crawler(fake_fetcher, storage, max_depth=3, max_pages=50,
                      num_workers=4)
    n = crawler.crawl(["http://test.local/a"])
    assert n == 4                       # a, b, c, d all reachable
    assert storage.page_count() == 4


def test_visited_set_prevents_recrawl(fake_fetcher, storage):
    # /c links back to /a (a cycle). Each page must be fetched exactly once.
    crawler = Crawler(fake_fetcher, storage, max_depth=5, max_pages=50,
                      num_workers=4)
    crawler.crawl(["http://test.local/a"])
    assert sorted(fake_fetcher.calls) == [
        "http://test.local/a",
        "http://test.local/b",
        "http://test.local/c",
        "http://test.local/d",
    ]
    # no URL fetched twice despite the cycle
    assert len(fake_fetcher.calls) == len(set(fake_fetcher.calls))


def test_max_depth_zero_only_seed(fake_fetcher, storage):
    crawler = Crawler(fake_fetcher, storage, max_depth=0, max_pages=50,
                      num_workers=1)
    n = crawler.crawl(["http://test.local/a"])
    assert n == 1
    assert fake_fetcher.calls == ["http://test.local/a"]


def test_max_depth_one(fake_fetcher, storage):
    # depth 0 = a; depth 1 = a's children (b, c). d is at depth 2 -> excluded.
    crawler = Crawler(fake_fetcher, storage, max_depth=1, max_pages=50,
                      num_workers=1)
    n = crawler.crawl(["http://test.local/a"])
    assert n == 3
    assert "http://test.local/d" not in fake_fetcher.calls


def test_max_pages_caps_crawl(fake_fetcher, storage):
    # single worker -> deterministic: seed + first link only
    crawler = Crawler(fake_fetcher, storage, max_depth=5, max_pages=2,
                      num_workers=1)
    n = crawler.crawl(["http://test.local/a"])
    assert n == 2
    assert storage.page_count() == 2


def test_same_domain_blocks_offsite_links(make_fetcher, storage):
    pages = {
        "http://site.local/home": (
            '<title>Home</title>'
            '<a href="http://other.com/x">offsite</a>'
            '<a href="/local">onsite</a>'
        ),
        "http://site.local/local": "<title>Local</title><p>hi</p>",
        "http://other.com/x": "<title>Other</title><p>should not crawl</p>",
    }
    fetcher = make_fetcher(pages)
    crawler = Crawler(fetcher, storage, max_depth=2, max_pages=50,
                      num_workers=2, same_domain=True)
    crawler.crawl(["http://site.local/home"])
    assert "http://other.com/x" not in fetcher.calls
    assert "http://site.local/local" in fetcher.calls


def test_handles_404_gracefully(make_fetcher, storage):
    pages = {
        "http://site.local/home": (
            '<title>Home</title><a href="/missing">dead link</a>'
        ),
        # /missing is absent -> FakeFetcher returns 404
    }
    fetcher = make_fetcher(pages)
    crawler = Crawler(fetcher, storage, max_depth=2, max_pages=50,
                      num_workers=2)
    n = crawler.crawl(["http://site.local/home"])
    assert n == 1                       # only the home page stored
