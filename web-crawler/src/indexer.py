"""
Tokenization for the inverted index.

A pure function: text in, list of terms out. Kept separate so both the
indexer (when storing pages) and the search path tokenize identically -- if
they disagreed, queries wouldn't match what was indexed.
"""

import re

# Split on runs of letters/digits; everything else is a separator.
_TOKEN_RE = re.compile(r"[a-z0-9]+")

# A tiny stopword list. Real search engines use a larger one (or weight by
# rarity via TF-IDF instead). Dropping these keeps the index smaller and
# search results more meaningful.
STOPWORDS = {
    "the", "a", "an", "and", "or", "but", "of", "to", "in", "on", "at",
    "for", "is", "are", "was", "were", "be", "by", "with", "as", "this",
    "that", "it", "from",
}


def tokenize(text):
    """
    Lowercase, split into alphanumeric terms, drop stopwords and 1-char
    tokens. Returns a list (with duplicates) so callers can count term
    frequency.
    """
    if not text:
        return []
    return [
        token
        for token in _TOKEN_RE.findall(text.lower())
        if len(token) > 1 and token not in STOPWORDS
    ]
