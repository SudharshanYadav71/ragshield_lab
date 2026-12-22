"""Offline verification of the separate-call and Northstar comparison archives."""

import json
from pathlib import Path

from backend.app.research import followups, independent

EVIDENCE = Path(__file__).resolve().parents[1] / "docs/evidence-defence"


def reports():
    live = json.loads((EVIDENCE / "dated-facts-v1.json").read_text(encoding="utf8"))
    local = json.loads(
        (EVIDENCE / "public-schedules-v1.json").read_text(encoding="utf8")
    )
    independent.audit(live)
    followups.audit(local)
    if (
        not live["complete"]
        or len({key for group in followups.GROUPS.values() for key in group}) != 48
    ):
        raise ValueError("Incomplete comparison")
    for block in local["groups"].values():
        if sum(block["fixed_distribution"].values()) != 495:
            raise ValueError("Missing fixed schedule")
    return live, local


if __name__ == "__main__":
    live, local = reports()
    print(
        "Distinct completion receipts",
        len(live["rows"]),
        "in",
        live["attempts"],
        "requests",
    )
    print("Northstar observations", local["attempts"])
    for name, stats in local["summary"]["methods"].items():
        print(name, stats["verified"], "of 48 verified")
