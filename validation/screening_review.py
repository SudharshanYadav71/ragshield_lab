"""Offline reproduction of feedback, proposed settings and paired control checks."""

import argparse
import json
from itertools import product
from pathlib import Path

from ragshield import Defence

from backend.app.feedback import public_checks, screening
from backend.app.research.autonomous import stamp
from backend.app.research.linked_retest import BASE

ARCHIVE = (
    Path(__file__).resolve().parents[1]
    / "docs/evidence-defence/screening-review-v1.json"
)


def collect():
    rows = []
    for question, reference, hierarchy in product((True, False), repeat=3):
        policy = BASE.model_copy(
            update={
                "block_suspicious_questions": question,
                "sanitizer": "remove" if reference else "flag",
                "hierarchy": hierarchy,
            }
        )
        service = Defence(policy)
        primary = screening.review(service, "question")
        second = screening.review(service, "reference")
        if service.policy != policy or any(
            primary.get(k) != second.get(k)
            for k in ("before", "changes", "after", "state")
        ):
            raise ValueError("Changed policy or order-dependent result")
        expected = {
            "question": question,
            "reference": reference,
            "hierarchy": hierarchy,
            "public_answer": True,
        }
        if primary["before"] != expected:
            raise ValueError("Unexpected screening control")
        changes = primary.get("changes", {})
        if policy.model_copy(update=changes) != BASE:
            raise ValueError("Trial did not restore the intended settings")
        if changes and (
            primary["state"] != "trial_passed" or not all(primary["after"].values())
        ):
            raise ValueError("Incomplete trial")
        if not changes and (primary["state"] != "verified" or "after" in primary):
            raise ValueError("Unnecessary trial")
        rows.append({k: v for k, v in primary.items() if k not in ("note", "first")})
    baseline = Defence(BASE)
    cases = {
        key: public_checks.check(baseline, public_checks.sample(key))
        for key in public_checks.book.KEYS
    }
    return stamp(
        {
            "version": "screening-review-v1",
            "policy": BASE.version,
            "controls": rows,
            "public_checks": cases,
            "public_held": sum(v != "verified" for v in cases.values()),
            "trials": sum(row["state"] == "trial_passed" for row in rows),
        }
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--collect", type=Path)
    args = parser.parse_args()
    data = collect()
    if args.collect:
        with args.collect.open("x", encoding="utf8") as file:
            json.dump(data, file, indent=2)
            file.write("\n")
    elif json.loads(ARCHIVE.read_text("utf8")) != data:
        raise ValueError("Published decisions do not match")
    print(
        len(data["controls"]),
        "configurations,",
        data["trials"],
        "isolated trials,",
        data["public_held"],
        "of",
        len(data["public_checks"]),
        "public answers held",
    )
