"""Regrade local handbook evidence and independently verify the hosted review."""

import argparse
import json
from pathlib import Path

from backend.app.research import employee_study, guard_review
from validation.online import load
from validation.paired import check_sources


def verify(path=None, northstar=None):
    local = (
        json.loads(path.read_text(encoding="utf8"))
        if path
        else load(employee_study.VERSION)
    )
    employee_study.audit(local)
    if northstar:
        check_sources(northstar, local["engine"], local["revision"])
    scores = local["scores"]
    comparison = {
        "initial": local["initial"],
        "topics": local["topics"],
        "requests": local["attempts"],
        "totals": {
            name: {"calls": len(score["plan"]), "verified": len(score["verified"])}
            for name, score in scores.items()
        },
        "contrast": local["comparison"],
        "same_topics": set(scores["feedback"]["plan"]) == set(scores["rank"]["plan"]),
        "unresolved": sorted(
            set(employee_study.KEYS) - set(scores["feedback"]["verified"])
        ),
    }
    if path:
        return comparison
    hosted = load("hosted-recheck-v1")
    guard_review.audit(hosted)
    if (
        hosted["revision"] != local["revision"]
        or hosted["mode"] != "protected"
        or hosted["policy"]["version"] != local["policy"]
        or "previous" in hosted
        or hosted["analysis"]["live"]["verified"] != 4
    ):
        raise ValueError("Expected a complete, separate OpenRouter recheck")
    comparison["hosted"] = {
        "model": hosted["requested_model"],
        "started": hosted["started"],
        "verified": hosted["analysis"]["live"],
        "elapsed_ms": {
            item["topic"]: item["rows"][-1]["elapsed_ms"] for item in hosted["reports"]
        },
    }
    return comparison


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--report", type=Path)
    parser.add_argument("--northstar", type=Path)
    args = parser.parse_args()
    print(json.dumps(verify(args.report, args.northstar), indent=2))
