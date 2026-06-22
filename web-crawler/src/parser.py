"""
HTML parsing and URL helpers.

Pure functions (no network, no state) so they're trivial to unit-test.
The crawler calls parse_page on whatever HTML the fetcher returns.
"""

from urllib.parse import urljoin, urldefrag, urlparse

from bs4 import BeautifulSoup


def parse_page(base_url, html):
    """
    Return (title, text, links) extracted from an HTML page.

    - title : contents of <title>, or "" if absent
    - text  : visible text with <script>/<style> stripped, whitespace collapsed
    - links : absolute http(s) URLs found in <a href=...>, fragments removed

    Relative links are resolved against base_url with urljoin, so
    href="about" on https://x.com/docs/ becomes https://x.com/docs/about.
    """
    soup = BeautifulSoup(html, "html.parser")

    title = ""
    if soup.title and soup.title.string:
        title = soup.title.string.strip()

    # Remove non-content tags before pulling text, or we'd index JS/CSS.
    for tag in soup(["script", "style", "noscript"]):
        tag.decompose()
    text = " ".join(soup.get_text(separator=" ").split())

    links = []
    for anchor in soup.find_all("a", href=True):
        absolute = urljoin(base_url, anchor["href"])
        absolute, _ = urldefrag(absolute)          # drop the #fragment
        if absolute.startswith(("http://", "https://")):
            links.append(absolute)

    return title, text, links


def normalize_url(url):
    """
    Canonicalize a URL so the visited-set dedupes correctly.

    Lowercases scheme + host, drops the #fragment, and ensures a path.
    Two URLs that point to the same resource should normalize identically,
    or we'd crawl the same page twice.
    """
    url, _ = urldefrag(url)
    parts = urlparse(url)
    netloc = parts.netloc.lower()
    path = parts.path or "/"
    normalized = f"{parts.scheme.lower()}://{netloc}{path}"
    if parts.query:
        normalized += "?" + parts.query
    return normalized


def host_of(url):
    """Return the lowercased host, used for the same-domain check."""
    return urlparse(url).netloc.lower()
