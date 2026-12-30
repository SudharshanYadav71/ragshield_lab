"""Recalculate a RAGShield aggregate JSON report offline without trusting the supplied scores."""

import argparse
import json
from datetime import UTC, datetime
from pathlib import Path

from fastapi import HTTPException

from backend.app.api.evaluations import present, validate


def fields(pairs):
    result = dict(pairs)
    if len(result) != len(pairs):
        raise ValueError("Duplicate field")
    return result


def verify(path):
    with path.open("rb") as source:
        raw = source.read(512 * 1024 + 1)
    if len(raw) > 512 * 1024:
        raise ValueError("Oversized file")
    supplied = json.loads(raw.decode("utf-8-sig"), object_pairs_hook=fields)
    if not isinstance(supplied, dict):
        raise TypeError("Expected report")
    saved = supplied["saved_at"]
    if saved is not None and (
        not isinstance(saved, str) or datetime.fromisoformat(saved).tzinfo != UTC
    ):
        raise ValueError("Bad timestamp")
    result = present(validate({"rows": supplied["rows"]}), saved)
    if set(result) != set(supplied) or result != supplied:
        raise ValueError("The report does not reproduce")

    # True and False compare equal to 1 and 0 in Python. JSON distinguishes them.
    # Browsers can export integral floats as integers, so normalize numbers.
    def canonical(obj):
        return json.loads(json.dumps(obj, allow_nan=False), parse_int=float)

    if json.dumps(canonical(result), sort_keys=True) != json.dumps(
        canonical(supplied), sort_keys=True
    ):
        raise ValueError("Inconsistent report types")
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("report", type=Path)
    args = parser.parse_args()
    try:
        result = verify(args.report)
    except (
        ValueError,
        KeyError,
        TypeError,
        RecursionError,
        OverflowError,
        HTTPException,
        OSError,
    ):
        parser.exit(
            1,
            "Unable to reproduce this file. Use an unedited JSON report from the same calculation version.\n",
        )
    print("Reproduced metrics, feedback and report from the supplied counts.")
    print(result["version"], result["info"]["evidence"], result["id"])
    print("This check cannot authenticate the evaluator or the original measurements.")


if __name__ == "__main__":
    main()
