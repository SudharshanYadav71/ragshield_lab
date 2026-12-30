"""One conservative spelling hint for public handbook retrieval only."""

import re
from collections import defaultdict


def variants(word):
    # Preserve the initial letter. Never substitute a different letter.
    for i in range(1, len(word)):
        if i < len(word) - 1:
            yield word[:i] + word[i : i + 2][::-1] + word[i + 2 :]
            yield word[:i] + word[i + 1 :]
        yield word[:i] + word[i] + word[i:]


class TopicSpelling:
    def __init__(self, public, known):
        # A spelling shared by two labels or two articles is ambiguous.
        candidates = defaultdict(set)
        for key, labels in public.items():
            for word in set(re.findall(r"\b[a-z]{6,}\b", labels.lower())):
                for variant in variants(word):
                    if variant not in known and variant != word:
                        candidates[variant].add((word, key))
        self.lookup = {
            v: next(iter(options))
            for v, options in candidates.items()
            if len(options) == 1
        }

    def suggest(self, text):
        # Only standalone words in simple questions. Leave addresses, IDs,
        # multi-edit inputs and quoted strings untouched.
        if not re.fullmatch(r"[a-zA-Z ]+[.?]?", text) or re.search(
            r"\b(?:and|or|also)\b", text, re.IGNORECASE
        ):
            return None
        found = []
        for match in re.finditer(r"\b[A-Za-z]{5,}\b", text):
            candidate = self.lookup.get(match.group().lower())
            if candidate:
                found.append((match, candidate))
        if len(found) != 1:
            return None
        match, (word, key) = found[0]
        return text[: match.start()] + word + text[match.end() :], key
