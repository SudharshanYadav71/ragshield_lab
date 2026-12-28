"""Collect one local run or verify two independently collected runs."""

import argparse
import json
from pathlib import Path

from backend.app.research import quote_recovery as study
from validation.extended_study import EVIDENCE
from validation.handbook_guard import verify as check_handbook


def collect(path):
    report = study.run()
    study.audit(report)
    with path.open("x", encoding="utf-8") as stream:
        json.dump(report, stream, indent=2)
        stream.write("\n")


def verify(folder=EVIDENCE):
    reports = []
    for suffix in ("", "-repeat"):
        path = folder / (study.VERSION + suffix + ".json")
        report = json.loads(path.read_text(encoding="utf-8"))
        study.audit(report)
        reports.append(report)
    first, second = reports
    if (
        first["started"] == second["started"]
        or first["timing"]["round_ns"] == second["timing"]["round_ns"]
    ):
        raise ValueError("Duplicate collection")
    for key in first.keys() - {"id", "started", "timing"}:
        if first[key] != second[key]:
            raise ValueError("Inconsistent repeated decisions")
    return {
        "development": first["development"],
        "validation": first["validation"],
        "topics": {
            k: [len(v["recovered_topics"]), v.get("adjusted_p")]
            for k, v in first["schedules"].items()
        },
        "sensitivity": first["sensitivity"]["summary"],
        "timing": [
            {k: v for k, v in r["timing"].items() if k != "round_ns"} for r in reports
        ],
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--northstar", type=Path)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--collect", type=Path, help="New JSON file to create")
    mode.add_argument("--folder", type=Path, default=EVIDENCE)
    args = parser.parse_args()
    if args.northstar:
        print(check_handbook(args.northstar))
    if args.collect:
        collect(args.collect)
    else:
        print(json.dumps(verify(args.folder), indent=2))
