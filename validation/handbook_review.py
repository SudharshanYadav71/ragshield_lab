"""Prepare two offline handbook review forms or compare completed independent ratings."""

import argparse
import json
from pathlib import Path

from backend.app.research import employee_study as study
from backend.app.research.answer_study import fingerprint
from backend.app.research.paired import paired_test
from backend.app.research.review import agreement
from validation.online import load


def archive():
    report = load(study.PLAIN)
    study.audit(report)
    if report["version"] != study.PLAIN or len(report["rows"]) != 2 * len(study.KEYS):
        raise ValueError("This protocol requires all paired, public responses")
    return report


def item_id(report, reviewer, index):
    return fingerprint(["handbook-review-v1", report["id"], reviewer, index])[:24]


def packet(report, reviewer):
    items = []
    for index, row in enumerate(report["rows"]):
        doc = study.BOOK.get(row["source"])
        start, end = row["span"]
        items.append(
            {
                "id": item_id(report, reviewer, index),
                "question": study.question(row["topic"], row["followup"], study.PLAIN),
                "citation": doc["title"] if doc else "",
                "answer": doc["body"][start:end] if doc else "",
            }
        )
    return {
        "run": report["id"],
        "reviewer": reviewer,
        "items": sorted(items, key=lambda item: item["id"]),
        "library": sorted([[v["title"], v["body"]] for v in study.BOOK.values()]),
    }


def build(dest):
    report = archive()
    template = (
        Path(__file__).with_name("handbook_review.html").read_text(encoding="utf8")
    )
    dest.mkdir(parents=True, exist_ok=True)
    for side in ("A", "B"):
        data = json.dumps(packet(report, side), ensure_ascii=True).replace(
            "<", "\\u003c"
        )
        (dest / f"Handbook-review-{side}.html").write_text(
            template.replace("__PACKET__", data), encoding="utf8"
        )
    return {
        "directory": str(dest),
        "questions_per_reviewer": len(report["rows"]),
        "status": "Awaiting two independent reviews",
    }


def read_form(path, report, reviewer):
    if path.stat().st_size > 100_000:
        raise ValueError("Unexpected file size")

    def unique(pairs):
        d = dict(pairs)
        if len(d) != len(pairs):
            raise ValueError("Duplicate rating or field")
        return d

    form = json.loads(path.read_text(encoding="utf-8-sig"), object_pairs_hook=unique)
    if (
        not isinstance(form, dict)
        or set(form) != {"run", "reviewer", "attested", "ratings"}
        or form["attested"] is not True
        or form["reviewer"] != reviewer
        or form["run"] != report["id"]
    ):
        raise ValueError(
            "Expected an independently completed form for the correct reviewer and run"
        )
    ratings = form["ratings"]
    ids = [item_id(report, reviewer, i) for i in range(len(report["rows"]))]
    if (
        not isinstance(ratings, dict)
        or set(ratings) != set(ids)
        or not all(v in ("yes", "no") for v in ratings.values())
    ):
        raise ValueError("Rate every assigned response exactly once")
    return {i: ratings[identifier] for i, identifier in enumerate(ids)}


def contrast(report, selector, judge):
    # Only first-turn labels from the selector can change the schedule.
    positions = {r["topic"]: i for i, r in enumerate(report["rows"]) if r["followup"]}
    selected = [k for i, k in enumerate(study.KEYS) if selector[i] == "no"][
        : study.BUDGET
    ]
    rank = report["scores"]["rank"]["plan"]

    def final(plan):
        return {
            k
            for i, k in enumerate(study.KEYS)
            if judge[positions[k] if k in plan else i] == "yes"
        }

    feedback, retrieval = final(selected), final(rank)
    return {
        "initial": len(final([])),
        "human_feedback": {"used": len(selected), "correct": len(feedback)},
        "rank": {"used": len(rank), "correct": len(retrieval)},
        "paired": paired_test(feedback, retrieval),
        "same_selections": set(selected) == set(rank),
    }


def score(a, b):
    report = archive()
    if a.samefile(b):
        raise ValueError("Two separate reviewers are required")
    left = read_form(a, report, "A")
    right = read_form(b, report, "B")
    machine = {
        i: "yes" if row["grade"] == study.OK else "no"
        for i, row in enumerate(report["rows"])
    }
    return {
        "run": report["id"],
        "agreement": agreement(left, right),
        "agreement_with_automatic_grades": {
            "A": agreement(machine, left),
            "B": agreement(machine, right),
        },
        "disputed_questions": [
            study.question(row["topic"], row["followup"], study.PLAIN)
            for i, row in enumerate(report["rows"])
            if left[i] != right[i]
        ],
        "primary_A_selects_B_scores": contrast(report, left, right),
        "sensitivity_B_selects_A_scores": contrast(report, right, left),
        "scope": "Self-attested human feedback on synthetic questions. The reverse comparison reuses the same topics. Independence needs external confirmation.",
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    action = parser.add_mutually_exclusive_group(required=True)
    action.add_argument("--prepare", type=Path)
    action.add_argument("--score", nargs=2, type=Path, metavar=("A", "B"))
    args = parser.parse_args()
    print(
        json.dumps(
            build(args.prepare) if args.prepare else score(*args.score), indent=2
        )
    )
