"""Verify the two-round local Northstar trial or a dashboard evidence download."""

import argparse
import json
from pathlib import Path

from backend.app.research import linked_retest as study
from validation.extended_study import EVIDENCE
from validation.paired import check_sources

ARCHIVE = EVIDENCE / (study.VERSION + ".json")


def verify(path=ARCHIVE, northstar=None):
    report = json.loads(path.read_text(encoding="utf-8"))
    study.audit(report)
    if northstar:
        check_sources(northstar, report["engine"], report["revision"])
    return {
        "attempts": report["attempts"],
        "repeatable": report["repeatable"],
        "offline_losses": report["lost_paraphrases"],
        "offline_recovery": {
            key: result["counts"] for key, result in report.get("recovery", {}).items()
        },
        "rounds": [
            {
                "verified": {
                    name: {arm: len(method[arm]["verified"]) for arm in study.ARMS}
                    for name, method in observation["results"].items()
                },
                "new_holds": observation["new_holds"],
                "different_grades": observation["different_grades"],
                "median_ms": observation["median_ms"],
                "diagnostic": observation.get("diagnostic"),
                "contrasts": observation["contrasts"],
            }
            for observation in report["summaries"]
        ],
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--report", type=Path, default=ARCHIVE)
    parser.add_argument("--northstar", type=Path)
    args = parser.parse_args()
    print(json.dumps(verify(args.report, args.northstar), indent=2))
