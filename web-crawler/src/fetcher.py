"""
The HTTP fetcher.

This is deliberately a small, swappable component. The crawler depends on the
*interface* (a .fetch(url) -> (status, html) method), not on requests. That's
why tests can inject a FakeFetcher and run with zero network access -- the
single most useful design decision in this project for testability.

HttpFetcher is what you'd use for real crawling. robots.txt support is
optional and off by default to keep the local demo simple; for crawling real
sites you should turn it on (it's the polite, and often required, thing).
"""

import urllib.robotparser
from urllib.parse import urlparse

import requests
from requests.adapters import HTTPAdapter


class HttpFetcher:
    def __init__(self, timeout=5.0, user_agent="mini-crawler/0.1",
                 respect_robots=False, bypass_proxy=False, pool_maxsize=10):
        self.timeout = timeout
        self.user_agent = user_agent
        self.respect_robots = respect_robots
        self._session = requests.Session()
        self._session.headers.update({"User-Agent": user_agent})

        # Size the connection pool to the number of concurrent workers, or
        # the pool throttles parallel requests to the same host (the default
        # is 10) and the thread pool can't actually run wide.
        adapter = HTTPAdapter(pool_connections=pool_maxsize,
                              pool_maxsize=pool_maxsize)
        self._session.mount("http://", adapter)
        self._session.mount("https://", adapter)

        if bypass_proxy:
            # Ignore HTTP(S)_PROXY env vars -- needed when hitting localhost
            # behind a corporate/CI proxy.
            self._session.trust_env = False
            self._session.proxies = {}
        self._robots_cache = {}  # host -> RobotFileParser

    def fetch(self, url):
        """Return (status_code, html). On any error, return (0, "")."""
        if self.respect_robots and not self._allowed(url):
            return 999, ""  # 999 = blocked by robots (our own convention)
        try:
            resp = self._session.get(url, timeout=self.timeout)
        except requests.RequestException:
            return 0, ""
        content_type = resp.headers.get("Content-Type", "")
        if "html" not in content_type and content_type:
            return resp.status_code, ""  # skip non-HTML (PDFs, images, ...)
        return resp.status_code, resp.text

    def _allowed(self, url):
        parts = urlparse(url)
        host = parts.netloc
        rp = self._robots_cache.get(host)
        if rp is None:
            rp = urllib.robotparser.RobotFileParser()
            rp.set_url(f"{parts.scheme}://{host}/robots.txt")
            try:
                rp.read()
            except Exception:
                rp = None  # if robots.txt can't be read, don't block
            self._robots_cache[host] = rp
        if rp is None:
            return True
        return rp.can_fetch(self.user_agent, url)
