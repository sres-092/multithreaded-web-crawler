def test_save_and_count(storage):
    pid = storage.save_page("http://x.com/1", "Title One", "alpha beta", 0)
    assert pid is not None
    assert storage.page_count() == 1


def test_duplicate_url_returns_none(storage):
    storage.save_page("http://x.com/1", "T", "alpha", 0)
    again = storage.save_page("http://x.com/1", "T", "alpha", 0)
    assert again is None
    assert storage.page_count() == 1


def test_search_finds_indexed_term(storage):
    storage.save_page("http://x.com/1", "Cats", "cats are great pets", 0)
    storage.save_page("http://x.com/2", "Dogs", "dogs are loyal pets", 0)
    results = storage.search("cats")
    assert len(results) == 1
    assert results[0]["url"] == "http://x.com/1"


def test_search_ranks_more_matches_higher(storage):
    # page 1 matches both query terms; page 2 matches only one
    storage.save_page("http://x.com/1", "", "python concurrency tutorial", 0)
    storage.save_page("http://x.com/2", "", "python basics only", 0)
    results = storage.search("python concurrency")
    assert results[0]["url"] == "http://x.com/1"
    assert results[0]["matched"] == 2


def test_search_ranks_by_frequency_on_tie(storage):
    storage.save_page("http://x.com/1", "", "spam spam spam eggs", 0)
    storage.save_page("http://x.com/2", "", "spam eggs", 0)
    results = storage.search("spam")
    assert results[0]["url"] == "http://x.com/1"   # higher freq wins


def test_search_empty_query(storage):
    storage.save_page("http://x.com/1", "T", "text", 0)
    assert storage.search("") == []
    assert storage.search("the and of") == []      # all stopwords


def test_search_no_match(storage):
    storage.save_page("http://x.com/1", "T", "alpha beta", 0)
    assert storage.search("zzzzz") == []


def test_title_is_indexed(storage):
    storage.save_page("http://x.com/1", "Quantum", "unrelated body text", 0)
    results = storage.search("quantum")
    assert len(results) == 1
