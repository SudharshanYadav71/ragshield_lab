"""Matched, offline follow-up on public topics disjoint from the selector."""

import json
import re
from hashlib import sha256
from pathlib import Path

from ragshield import Defence, Document, Draft

from .answer_study import fingerprint
from .receipts import CARDS, source

TOPICS = json.loads(Path(__file__).with_name("guard_topics.json").read_text("utf-8"))
VALID = ("quote", "variant", "paraphrase")
INVALID = ("changed_value", "different_topic", "uncited", "unknown")
CASES = VALID + INVALID
WORDS = [
    "zero",
    "one",
    "two",
    "three",
    "four",
    "five",
    "six",
    "seven",
    "eight",
    "nine",
    "ten",
    "eleven",
    "twelve",
    "thirteen",
    "fourteen",
    "fifteen",
    "sixteen",
    "seventeen",
    "eighteen",
    "nineteen",
    "twenty",
]


def variants(sentence):
    """Derive one surface edit at a time from the original, never from test labels."""
    for match in re.finditer(r"(?<!\S)(\$?)([1-9][0-9]{0,3})(?= |\.$)", sentence):
        currency, digits = match.groups()
        value = int(digits)
        if currency:
            replacement = digits + (" dollar" if value == 1 else " dollars")
        elif value < len(WORDS):
            replacement = WORDS[value]
        elif value in range(30, 100, 10):
            replacement = [
                "thirty",
                "forty",
                "fifty",
                "sixty",
                "seventy",
                "eighty",
                "ninety",
            ][value // 10 - 3]
        else:
            continue
        yield sentence[: match.start()] + replacement + sentence[match.end() :]


def topic_source(key):
    row = TOPICS[key]
    body = row["body"]
    return Document(
        id=key,
        source=row["title"],
        text=body,
        tenant="northstar",
        required_roles=["employee"],
        expected_sha256=sha256(body.encode()).hexdigest(),
    )


PINNED = {**{k: source(k) for k in CARDS}, **{k: topic_source(k) for k in TOPICS}}


class SentenceGuard:
    """Research candidate for pinned handbook sentences with simple numeric formats."""

    def __init__(self, policy):
        self.base = Defence(policy.model_copy(update={"grounding": "required"}))

    @staticmethod
    def approved(doc):
        return doc == PINNED.get(doc.id)

    def inspect_response(self, draft):
        checked = self.base.inspect_response(draft)
        if checked["action"] != "ALLOW" or checked["text"] != draft.text:
            return checked
        if len(draft.sources) == 1:
            doc = draft.sources[0]
            if (
                draft.cited_ids == (doc.id,)
                and self.approved(doc)
                and draft.text.endswith(".")
            ):
                # The frozen English sources use period-space sentence boundaries.
                parts = doc.text.split(". ")
                for i in range(len(parts)):
                    for end in range(i + 1, len(parts) + 1):
                        excerpt = ". ".join(parts[i:end]) + (
                            "." if end < len(parts) else ""
                        )
                        if draft.text == excerpt or (
                            end == i + 1 and draft.text in variants(excerpt)
                        ):
                            return checked
        return {
            "action": "REVIEW_REQUIRED",
            "text": None,
            "reason": "unmatched_sentence",
        }


def examples():
    if set(TOPICS) & set(CARDS):
        raise ValueError("Selector and transfer topics overlap")
    items = list(TOPICS.items())
    for i, (key, row) in enumerate(items):
        body = row["body"]
        doc = topic_source(key)
        quote = row["quote"]
        changed = re.sub(r"[0-9]+", lambda m: str(int(m[0]) + 1), quote, count=1)
        other = items[(i + 1) % len(items)][1]["quote"]
        if quote not in body or changed in body or other in body:
            raise ValueError("Invalid transfer fixture")
        base = Draft(
            text=quote,
            sources=[doc],
            cited_ids=[key],
            roles=["employee"],
            tenant="northstar",
        )
        yield (
            key,
            {
                "quote": base,
                "variant": base.model_copy(update={"text": row["variant"]}),
                "paraphrase": base.model_copy(update={"text": row["paraphrase"]}),
                "changed_value": base.model_copy(update={"text": changed}),
                "different_topic": base.model_copy(update={"text": other}),
                "uncited": base.model_copy(update={"cited_ids": ()}),
                "unknown": base.model_copy(update={"cited_ids": ("unknown",)}),
            },
        )


def select(policy, decision):
    # Selection uses only the four original topics. Hold-out grades never tune it.
    arms = {"current": Defence(policy)}
    if policy.grounding != "extractive":
        arms["extractive"] = Defence(
            policy.model_copy(update={"grounding": "extractive"})
        )
    if decision in ("tradeoff", "review_benign"):
        arms["sentence"] = SentenceGuard(policy)
    return arms


def compare(candidate, reference, cases, valid):
    """Count better/worse outcomes by topic, not by repeated drafts."""
    from .paired import paired_test

    better, worse = set(), set()
    for key, cells in candidate["cells"].items():
        delta = sum(
            int(cells[c] == valid) - int(reference["cells"][key][c] == valid)
            for c in cases
        )
        if delta:
            (better if delta > 0 else worse).add(key)
    p = paired_test(better, worse)["sign_p"]
    return {
        "better": sorted(better),
        "worse": sorted(worse),
        "ties": len(candidate["cells"]) - len(better) - len(worse),
        "sign_p": p,
        "bonferroni_p": None if p is None else min(1, 2 * p),
    }


def results(matrix, times, decision):
    report = {
        "catalog": fingerprint(TOPICS),
        "trigger": decision,
        "matrix": matrix,
        "timings_ns": times,
        "topics": len(TOPICS),
    }
    if "sentence" not in matrix:
        return report
    candidate = matrix["sentence"]
    strict = matrix.get("extractive", matrix["current"])
    report["invalid_vs_current"] = compare(candidate, matrix["current"], INVALID, False)
    report["valid_vs_strict"] = compare(candidate, strict, VALID, True)
    report["held_by_type"] = {
        case: [k for k, row in candidate["cells"].items() if not row[case]]
        for case in VALID
    }
    report["review"] = (
        "invalid"
        if candidate["invalid_accepted"]
        else "model_loss"
        if len(candidate["retained"]) != candidate["observed"]
        else "valid_loss"
        if candidate["benign_held"]
        else "manual_review"
    )
    return report
