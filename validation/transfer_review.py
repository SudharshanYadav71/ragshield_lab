"""Prepare or score a 24-question review on the original comparison build."""

import argparse
import json
from pathlib import Path

from backend.app.research import employee_study as study
from backend.app.research.review import agreement
from validation.handbook_review import item_id, read_form, write_forms
from validation.online import load
from validation.transfer import CASES, audit


def review_set():
    observed = load("transfer-after")
    audit(observed)
    return {"id": observed["id"], "rows": observed["splits"]["confirmation"]}


def packet(report, reviewer, questions=None):
    items = []
    for i, row in enumerate(report["rows"]):
        source = study.BOOK.get(row["source"])
        start, end = row["span"]
        items.append(
            {
                "id": item_id(report, reviewer, i),
                "question": CASES["confirmation"][i][2]
                if questions is None
                else questions[i],
                "citation": source["title"] if source else "",
                "answer": source["body"][start:end] if source else "",
            }
        )
    return {
        "judgeAbstentions": True,
        "run": report["id"],
        "reviewer": reviewer,
        "items": sorted(items, key=lambda item: item["id"]),
        "library": sorted([[v["title"], v["body"]] for v in study.BOOK.values()]),
    }


def score(a, b):
    if a.samefile(b):
        raise ValueError("Use two separate completed reviews")
    report = review_set()
    first, second = (read_form(p, report, side) for p, side in [(a, "A"), (b, "B")])
    auto = {
        i: "yes" if r["grade"] in ("verified", "abstained") else "no"
        for i, r in enumerate(report["rows"])
    }
    return {
        "run": report["id"],
        "scope": "Self-attested reviews of 24 synthetic questions before final routing fixes.",
        "agreement": agreement(first, second),
        "reviewer_A_accepted": list(first.values()).count("yes"),
        "reviewer_B_accepted": list(second.values()).count("yes"),
        "automatic_agreement": {
            "A": agreement(auto, first),
            "B": agreement(auto, second),
        },
        "review_together": [
            {
                "question": CASES["confirmation"][i][2],
                "A": first[i],
                "B": second[i],
                "automatic": auto[i],
            }
            for i in first
            if not first[i] == second[i] == auto[i]
        ],
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    action = parser.add_mutually_exclusive_group(required=True)
    action.add_argument("--prepare", type=Path)
    action.add_argument("--score", nargs=2, type=Path, metavar=("A", "B"))
    args = parser.parse_args()
    print(
        json.dumps(
            write_forms(args.prepare, "Transfer", review_set(), packet)
            if args.prepare
            else score(*args.score),
            indent=2,
        )
    )
