"""
Shared test fixtures.

FakeFetcher lets every crawler test run with NO network: it serves HTML from
an in-memory dict keyed by URL. Because the crawler depends only on the
.fetch(url) interface, swapping the real HttpFetcher for this is seamless --
that's the payoff of injecting the fetcher.
"""

import threading

import pytest

from src.storage import Storage


class FakeFetcher:
    """Serves canned HTML by URL. Records every URL fetched, thread-safely."""

    def __init__(self, pages):
        self.pages = pages          # {url: html}
        self.calls = []
        self._lock = threading.Lock()

    def fetch(self, url):
        with self._lock:
            self.calls.append(url)
        html = self.pages.get(url)
        if html is None:
            return 404, ""
        return 200, html


# A small interlinked site. Note the cycle: /c links back to /a, which tests
# that the visited set stops us re-crawling.
SAMPLE_PAGES = {
    "http://test.local/a": """
        <html><head><title>Alpha Page</title></head>
        <body><h1>Alpha</h1>
        <p>python concurrency and threads make crawling fast</p>
        <a href="/b">to b</a> <a href="/c">to c</a>
        </body></html>
    """,
    "http://test.local/b": """
        <html><head><title>Beta Page</title></head>
        <body><p>beta talks about python and databases and indexing</p>
        <a href="/c">to c</a> <a href="/d">to d</a>
        </body></html>
    """,
    "http://test.local/c": """
        <html><head><title>Gamma Page</title></head>
        <body><p>gamma covers search ranking and indexing</p>
        <a href="/a">back to a</a>
        </body></html>
    """,
    "http://test.local/d": """
        <html><head><title>Delta Page</title></head>
        <body><p>delta is a leaf page about databases</p></body></html>
    """,
}


@pytest.fixture
def sample_pages():
    return dict(SAMPLE_PAGES)


@pytest.fixture
def fake_fetcher(sample_pages):
    return FakeFetcher(sample_pages)


@pytest.fixture
def make_fetcher():
    """Factory so a test can build a FakeFetcher with its own pages dict."""
    def _make(pages):
        return FakeFetcher(pages)
    return _make


@pytest.fixture
def storage():
    s = Storage(":memory:")
    yield s
    s.close()
