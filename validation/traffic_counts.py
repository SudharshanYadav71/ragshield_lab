"""Offline evaluation of reviewed aggregate counts. Never accepts chat text."""

import argparse
import json
from pathlib import Path

# Each question contributes once to either answer or decline, never both.
FIELDS = {
    "both_correct",
    "feedback_only",
    "retrieval_only",
    "both_incorrect",
    "initial_correct",
    "feedback_followups",
    "retrieval_followups",
}


def validate(group):
    if (
        not isinstance(group, dict)
        or set(group) != FIELDS
        or any(type(n) is not int or not 0 <= n <= 1_000_000 for n in group.values())
    ):
        raise ValueError("Use only the specified nonnegative aggregate counts")
    n = sum(
        group[k]
        for k in FIELDS
        - {"initial_correct", "feedback_followups", "retrieval_followups"}
    )
    if (
        group["initial_correct"] > n
        or max(group["feedback_followups"], group["retrieval_followups"]) > n
    ):
        raise ValueError("Counts exceed group size")
    return n


def analyze(data):
    if not isinstance(data, dict) or set(data) != {"answer", "decline"}:
        raise ValueError(
            "Provide both reviewed decision groups without additional fields"
        )
    result = {}
    for name, group in data.items():
        n = validate(group)
        if not n:
            raise ValueError("Review at least one request from each group")
        result[name] = {
            "total": n,
            "initial_correct": group["initial_correct"],
            "feedback_correct": group["both_correct"] + group["feedback_only"],
            "retrieval_correct": group["both_correct"] + group["retrieval_only"],
            "feedback_extra": group["feedback_followups"],
            "retrieval_extra": group["retrieval_followups"],
        }
        for key in ("feedback", "retrieval"):
            if (
                abs(result[name][key + "_correct"] - group["initial_correct"])
                > group[key + "_followups"]
            ):
                raise ValueError("Changes exceed follow-up calls")
        if (
            group["feedback_only"] + group["retrieval_only"]
            > group["feedback_followups"] + group["retrieval_followups"]
        ):
            raise ValueError("Disagreements exceed the budget")
    totals = {k: sum(g[k] for g in result.values()) for k in result["answer"]}
    if totals["feedback_extra"] != totals["retrieval_extra"]:
        raise ValueError("Use the same total follow-up budget")
    return {
        "scope": "User-supplied aggregate review. Origin and independence require external confirmation.",
        "groups": result,
        "totals": totals,
        "difference_pp": round(
            100
            * (totals["feedback_correct"] - totals["retrieval_correct"])
            / totals["total"],
            2,
        ),
    }


def unique(items):
    if len({k for k, _ in items}) != len(items):
        raise ValueError("Duplicate group or count")
    return dict(items)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    action = parser.add_mutually_exclusive_group(required=True)
    action.add_argument("--template", type=Path)
    action.add_argument("--review", type=Path)
    args = parser.parse_args()
    if args.template:
        with args.template.open("x", encoding="utf8") as out:
            json.dump(
                {name: dict.fromkeys(sorted(FIELDS)) for name in ("answer", "decline")},
                out,
                indent=2,
            )
    else:
        if args.review.stat().st_size > 8192:
            parser.error("Expect a small file of counts only")
        print(
            json.dumps(
                analyze(
                    json.loads(
                        args.review.read_text("utf-8-sig"), object_pairs_hook=unique
                    )
                ),
                indent=2,
            )
        )
