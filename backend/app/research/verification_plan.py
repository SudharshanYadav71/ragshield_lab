"""Fixed public controls and equal-budget allocation for the cross-domain study."""

import json
import math
import re
from collections import Counter
from pathlib import Path
from random import Random

from ..feedback.hold_ranking import order

VERSION = "public-verification-v1"
SEED = 812630
ROUNDS = 6
BUDGET = 3
METHODS = ("feedback", "fixed", "frozen", "similarity", "random")
DATA = json.loads(Path(__file__).with_name("public_panel.json").read_text("utf8"))
STOP = frozenset(
    [
        "with",
        "from",
        "before",
        "after",
        "through",
        "every",
        "when",
        "about",
        "into",
        "under",
        "this",
        "that",
        "each",
        "only",
        "have",
        "available",
        "until",
    ]
)


def tokens(text):
    return frozenset(re.findall(r"[^\W\d_]{4,}", text.casefold())) - STOP


def scenarios(articles):
    """Pick the two most frequent content terms, before making any SDK decision."""
    counts = Counter(w for _, text in articles for w in tokens(text))
    eligible = [w for w, n in counts.items() if 2 <= n <= 5]
    topics = sorted(eligible, key=lambda w: (-counts[w], w))[:2]
    if len(topics) != 2:
        raise ValueError("Need two qualifying terms per domain")
    return topics


def schedule(method, domain, catalog, incident, check):
    if method not in METHODS:
        raise ValueError("Unknown comparator")
    history = {incident: True}
    choices = [k for k in catalog if k != incident]
    if method == "random":
        Random(f"{SEED}/{domain}/{incident}").shuffle(choices)
    elif method == "frozen":
        choices = order(catalog, history)
    elif method == "similarity":

        def similarity(k):
            a, b = catalog[incident], catalog[k]
            return len(a & b) / math.sqrt(max(1, len(a) * len(b)))

        choices.sort(key=similarity, reverse=True)
    for i in range(BUDGET):
        key = order(catalog, history)[0] if method == "feedback" else choices[i]
        if key in history:
            raise ValueError("Repeated case")
        history[key] = check(key)
    return list(history)[1:]
