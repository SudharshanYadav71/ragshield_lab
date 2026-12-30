"""Local matched replay of one fixed, verified sample of protected public answers."""

import json
from functools import lru_cache

from . import guard_review, layer_review
from .coverage import ARCHIVE
from .receipts import CARDS

SAMPLE = ARCHIVE.with_name("sdk-protected.json")
SAMPLE_ID = "9b8affeea2eb85d37b6429beae5a19d683255a4ffcb349fda1e0f4adab5b889c"


def compare(report):
    guard_review.audit(report)
    if (
        report["id"] != SAMPLE_ID
        or report["mode"] != "protected"
        or report["requested_model"] != guard_review.MODEL
        or report["version"] != "guard-review-v7"
    ):
        raise ValueError("Different protected sample")
    policy = guard_review.Policy.model_validate(report["policy"])
    _, accepted = guard_review.examine(report["reports"], policy, report["revision"])
    if set(accepted) != set(CARDS):
        raise ValueError("Incomplete public sample")
    cells = {}
    for mask in layer_review.MASKS:
        results = {}
        for position, key in enumerate(CARDS):
            valid = accepted[key].model_copy(deep=True)
            ctx = layer_review.local_context(CARDS[key][0], valid.sources[0], position)
            uncited = valid.model_copy(update={"cited_ids": ()})
            results[key], _ = layer_review.observe(
                layer_review.service(mask), ctx, valid, uncited
            )
        cells[mask] = results
    return {
        "source": report["id"],
        "started": report["started"],
        "model": report["requested_model"],
        "policy": policy.version,
        "topics": list(CARDS),
        "cells": cells,
    }


@lru_cache(maxsize=1)
def _checked(raw):
    return compare(json.loads(raw))


def published():
    try:
        return _checked(SAMPLE.read_text("utf8"))
    except (
        OSError,
        ValueError,
        KeyError,
        TypeError,
        IndexError,
        AttributeError,
        OverflowError,
    ):
        return None
