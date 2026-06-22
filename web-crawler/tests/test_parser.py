from src.parser import parse_page, normalize_url, host_of


def test_extracts_title():
    title, _, _ = parse_page("http://x.com/", "<title>Hello World</title>")
    assert title == "Hello World"


def test_missing_title_is_empty():
    title, _, _ = parse_page("http://x.com/", "<p>no title here</p>")
    assert title == ""


def test_extracts_visible_text_without_scripts():
    html = """
        <title>T</title>
        <script>var x = 1; // should not appear</script>
        <style>.a { color: red }</style>
        <p>visible text here</p>
    """
    _, text, _ = parse_page("http://x.com/", html)
    assert "visible text here" in text
    assert "var x" not in text
    assert "color" not in text


def test_resolves_relative_links_to_absolute():
    html = '<a href="about">about</a> <a href="/contact">contact</a>'
    _, _, links = parse_page("http://x.com/docs/", html)
    assert "http://x.com/docs/about" in links
    assert "http://x.com/contact" in links


def test_keeps_only_http_links():
    html = '<a href="mailto:a@b.com">mail</a> <a href="http://x.com/p">page</a>'
    _, _, links = parse_page("http://x.com/", html)
    assert links == ["http://x.com/p"]


def test_normalize_drops_fragment_and_lowercases_host():
    assert normalize_url("HTTP://Example.COM/Path#section") == \
        "http://example.com/Path"


def test_normalize_adds_root_path():
    assert normalize_url("http://example.com") == "http://example.com/"


def test_host_of():
    assert host_of("http://example.com/a/b") == "example.com"
