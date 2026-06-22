"""
A local website for benchmarking -- so we can measure real HTTP crawling
without touching the internet.

Generates N interlinked pages and serves them from a threaded HTTP server.
Each response sleeps for `delay` seconds to simulate network latency; this is
what makes the single- vs multi-threaded difference visible (and is realistic
-- real crawling is dominated by waiting on the network).

ThreadingHTTPServer handles requests concurrently, so multiple crawler
workers can be "in flight" at once.
"""

import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

# A few common words sprinkled in so search has something to find.
_WORDS = ["python", "concurrency", "threads", "crawler", "search", "index",
          "database", "ranking", "network", "latency", "queue", "worker"]


def _page_html(page_id, num_pages, links_per_page=4):
    """Build one page that links to a handful of others by id."""
    words = " ".join(_WORDS[(page_id + i) % len(_WORDS)] for i in range(6))
    links = []
    for j in range(1, links_per_page + 1):
        target = (page_id * links_per_page + j) % num_pages
        links.append(f'<a href="/page/{target}">page {target}</a>')
    return (
        f"<html><head><title>Page {page_id}</title></head><body>"
        f"<h1>Page {page_id}</h1><p>{words}</p>"
        f"{' '.join(links)}</body></html>"
    )


class _Handler(BaseHTTPRequestHandler):
    num_pages = 100
    delay = 0.02

    def do_GET(self):
        if self.delay:
            import time
            time.sleep(self.delay)        # simulate network latency
        # path is /page/<id> ; anything else maps to page 0
        page_id = 0
        if self.path.startswith("/page/"):
            try:
                page_id = int(self.path.split("/")[2]) % self.num_pages
            except (ValueError, IndexError):
                page_id = 0
        body = _page_html(page_id, self.num_pages).encode("utf-8")
        self.send_response(200)
        self.send_header("Content-Type", "text/html")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, *args):
        pass                              # silence per-request logging


def start_local_site(num_pages=100, delay=0.02, port=0):
    """
    Start the server in a background thread. Returns (base_url, server).
    Call server.shutdown() when done.
    """
    _Handler.num_pages = num_pages
    _Handler.delay = delay
    server = ThreadingHTTPServer(("127.0.0.1", port), _Handler)
    actual_port = server.server_address[1]
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    return f"http://127.0.0.1:{actual_port}/page/0", server
