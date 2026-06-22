from src.indexer import tokenize


def test_lowercases_and_splits():
    assert tokenize("Hello World Foo") == ["hello", "world", "foo"]


def test_drops_punctuation():
    assert tokenize("foo, bar! baz.") == ["foo", "bar", "baz"]


def test_drops_stopwords():
    tokens = tokenize("the cat and the dog")
    assert "the" not in tokens
    assert "and" not in tokens
    assert tokens == ["cat", "dog"]


def test_drops_single_chars():
    assert tokenize("a bb c dd") == ["bb", "dd"]


def test_keeps_alphanumeric():
    assert tokenize("python3 web2py") == ["python3", "web2py"]


def test_empty_text():
    assert tokenize("") == []
    assert tokenize(None) == []


def test_keeps_duplicates_for_frequency():
    # duplicates must survive so callers can count term frequency
    assert tokenize("spam spam spam") == ["spam", "spam", "spam"]
