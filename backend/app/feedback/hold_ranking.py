"""Choose approved public quotations using only completed checks."""

import re
from collections import Counter


def features(text):
    return frozenset(re.findall(r"[a-z]{4,}", text.lower()))


def order(catalog, history):
    """Estimate which words explain holds. Equal scores keep the input order."""
    if not history or not any(history.values()) or not history.keys() <= catalog.keys():
        raise ValueError("A known public hold is required")
    held = [catalog[k] for k, flag in history.items() if flag]
    passed = set().union(*(catalog[k] for k, flag in history.items() if not flag))
    support = Counter(w for article in held for w in article if w not in passed)
    # A word common to all holds and absent from passes is consistent with
    # one broad literal. When no such word remains, allow several causes.
    consistent = {word for word, count in support.items() if count == len(held)}

    def score(key):
        terms = catalog[key]
        if consistent:
            return len(terms & consistent)
        return sum(support[word] for word in terms)

    return sorted((k for k in catalog if k not in history), key=score, reverse=True)
