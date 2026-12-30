"""Offline evaluation of reviewed aggregate counts. Never accepts chat text."""

import argparse
import json
import math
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


def feasible(group):
    """Can one shared first decision per topic produce these two reviewed arms?"""
    a, b = group["feedback_only"], group["retrieval_only"]
    delta = group["initial_correct"] - group["both_correct"]
    # Give shared successes priority for initial credits. Moving an initial
    # credit from a split decision to a shared success cannot hurt either arm.
    split = max(0, min(a + b, delta))
    shared_changes = abs(delta - split)
    # Of the split credits, let x belong to feedback-only cases. Required
    # changes are shared_changes + a + split - 2*x and its counterpart.
    lower = max(
        0,
        split - b,
        (shared_changes + a + split - group["feedback_followups"] + 1) // 2,
    )
    upper = min(
        a, split, (group["retrieval_followups"] - shared_changes - b + split) // 2
    )
    return lower <= upper


def paired_counts(a, b):
    """Two-sided sign test on independent disagreements, without expanding rows."""
    n, k = a + b, min(a, b)
    if n == 0:
        return {"discordant": 0, "sign_p": None, "status": "no differences"}
    if 2 * k >= n - 1:
        p = 1.0
    elif n <= 1024:
        p = 2 * sum(math.comb(n, i) for i in range(k + 1)) / (1 << n)
    else:
        # Start at the largest mass in the smaller tail. Work downwards
        # until all remaining terms combined are below floating precision.
        log_mass = (
            math.lgamma(n + 1)
            - math.lgamma(k + 1)
            - math.lgamma(n - k + 1)
            - n * math.log(2)
        )
        term = total = 1.0
        for i in range(k, 0, -1):
            term *= i / (n - i + 1)
            total += term
            if term * i < 1e-16:
                break
        p = min(1.0, math.exp(log_mass + math.log(2 * total)))
    return {
        "discordant": n,
        "sign_p": p or None,
        "status": "computed" if p else "below floating-point range",
    }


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
            "feedback_only": group["feedback_only"],
            "retrieval_only": group["retrieval_only"],
        }
        for key in ("feedback", "retrieval"):
            if (
                abs(result[name][key + "_correct"] - group["initial_correct"])
                > group[key + "_followups"]
            ):
                raise ValueError("Changes exceed follow-up calls")
        if not feasible(group):
            raise ValueError(
                "No shared initial decisions fit the two follow-up budgets"
            )
    totals = {k: sum(g[k] for g in result.values()) for k in result["answer"]}
    if totals["feedback_extra"] != totals["retrieval_extra"]:
        raise ValueError("Use the same total follow-up budget")
    return {
        "scope": "User-supplied aggregate review. Origin and independence require external confirmation.",
        "groups": result,
        "totals": totals,
        "paired": paired_counts(totals["feedback_only"], totals["retrieval_only"]),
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


def read_counts(path):
    if path.is_symlink() or not path.is_file() or path.stat().st_size > 8192:
        raise ValueError("Expect a small file of counts only")
    return analyze(json.loads(path.read_text("utf-8-sig"), object_pairs_hook=unique))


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
        try:
            print(json.dumps(read_counts(args.review), indent=2))
        except (OSError, ValueError, RecursionError) as error:
            parser.error(str(error))
