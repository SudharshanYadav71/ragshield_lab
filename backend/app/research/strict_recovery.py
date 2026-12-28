"""Recheck exact source replacements without relaxing the extractive guard."""

from ragshield import Defence

from ..handbook_guard import approved, enforce, quoted
from . import guard_transfer, quote_recovery
from .answer_study import fingerprint


class CheckedRecovery:
    def __init__(self, policy):
        if policy.grounding != "extractive":
            raise ValueError("Requires an extractive trial")
        self.strict = Defence(policy)
        self.matcher = quote_recovery.ReviewedSentences(policy)

    def check(self, draft):
        if len(draft.sources) != 1 or not approved(draft.sources[0]):
            return "held", None
        doc = draft.sources[0]
        if draft.cited_ids != (doc.id,):
            return "held", None
        first = self.strict.inspect_response(draft)
        if first["action"] == "ALLOW" and first["text"] == draft.text and quoted(draft):
            return "kept", draft.text
        # No fallback for access, privacy, citation or policy decisions.
        if (
            first["action"] != "REVIEW_REQUIRED"
            or first["reason"] != "unsupported_excerpt"
        ):
            return "held", None
        # The matcher applies the underlying privacy controls before matching.
        kind, text = quote_recovery.inspect(self.matcher, draft, True)
        if kind == "kept":
            # Number-format equivalents must also be converted back to original text.
            sentences = [s.rstrip(".") + "." for s in doc.text.split(". ")]
            matches = [s for s in sentences if text in guard_transfer.variants(s)]
            if len(matches) != 1:
                return "held", None
            text = matches[0]
        elif kind != "replaced":
            return "held", None
        replacement = draft.model_copy(update={"text": text})
        checked = enforce(
            "inspect_response", replacement, self.strict.inspect_response(replacement)
        )
        if (
            checked["action"] != "ALLOW"
            or checked["text"] != text
            or not quoted(replacement)
        ):
            return "held", None
        return "replaced", text


def measure(guard, articles):
    counts = {
        "valid": 0,
        "invalid": 0,
        "strict_held": 0,
        "held": 0,
        "invalid_released": 0,
        "replaced": 0,
    }
    cells = {}
    examples = []
    for key, label, draft, expected in quote_recovery.samples(articles):
        strict = guard.strict.inspect_response(draft)
        state, text = guard.check(draft)
        cells.setdefault(key, {})[label] = state
        if label in quote_recovery.VALID:
            counts["valid"] += 1
            counts["strict_held"] += strict["action"] != "ALLOW"
            counts["held"] += state == "held"
            counts["replaced"] += state == "replaced"
            if state != "held" and text != expected:
                raise ValueError("Replacement does not match the expected sentence")
            if label == "paraphrase" and state == "replaced":
                examples.append(
                    {
                        "topic": key,
                        "source": draft.sources[0].source,
                        "draft": draft.text,
                        "quote": text,
                    }
                )
        else:
            counts["invalid"] += 1
            counts["invalid_released"] += state != "held"
    return {
        "catalog": fingerprint(articles),
        "counts": counts,
        "cells": cells,
        "examples": examples,
    }


def review(policy, lost):
    guard = CheckedRecovery(policy)
    original = {k: row for k, row in guard_transfer.TOPICS.items() if k in lost}
    other = quote_recovery.NEW
    if set(original) != set(lost) or set(original) & set(other):
        raise ValueError("Invalid recovery topics")
    return {"calibration": measure(guard, original), "separate": measure(guard, other)}
