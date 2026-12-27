"""Verify the guard experiments and print a compact CSV without model calls."""

import argparse
import csv
import sys
from pathlib import Path

from backend.app.research import guard_review
from backend.app.research.receipts import CARDS
from validation.fixed_model import MODEL
from validation.online import load
from validation.paired import check_sources

ARCHIVE = (
    "guard-local-v1",
    "guard-linked-v1",
    "guard-linked-v1-repeat",
    "guard-fixed-v1",
    "guard-fixed-v1-repeat",
)


def verify(folder=None):
    seen = set()
    rows = []
    for name in ARCHIVE:
        r = load(name)
        guard_review.audit(r)
        if name.startswith("guard-fixed") and r.get("requested_model") != MODEL:
            raise ValueError("Study did not pin the expected model")
        if name == ARCHIVE[-1] and folder is not None:
            check_sources(folder, "MiniLM", r["revision"])
        batches = list(r["reports"])
        if "interruption" in r:
            batches.append(r["interruption"])
        for batch in batches:
            for row in batch["rows"]:
                if row["trace"] in seen:
                    raise ValueError("Duplicate callback identity")
                seen.add(row["trace"])
        data = r["analysis"]
        live = data["live"] or {}
        for arm, values in data["matrix"].items():
            rows.append(
                {
                    "study": name,
                    "policy": r["policy"]["version"],
                    "guard": arm,
                    "invalid_accepted": values["invalid_accepted"],
                    "invalid_total": values["invalid_total"],
                    "valid_held": values["benign_held"],
                    "valid_total": values["benign_total"],
                    "observed_excerpts": values["observed"],
                    "retained": len(values["retained"]),
                    "guard_us": values["median_us"],
                    "delta_pct": values["overhead_pct"],
                    "incomplete": live.get("unavailable"),
                    "skipped": live.get("unattempted"),
                    "decision": data["decision"],
                }
            )
    if folder is not None:
        import json

        cards = json.loads((folder / "handbook.json").read_text(encoding="utf-8"))
        for key, (_, title, body, _, _) in CARDS.items():
            matches = [
                (category + " / " + label, text)
                for item, category, label, _, text, *rest in cards
                if item == key
            ]
            if matches != [(title, body)]:
                raise ValueError("Handbook differs from pinned reference")
    return rows


if __name__ == "__main__":
    args = argparse.ArgumentParser(description=__doc__)
    args.add_argument(
        "--northstar",
        type=Path,
        help="Check the latest source revision and synthetic articles",
    )
    records = verify(args.parse_args().northstar)
    writer = csv.DictWriter(
        sys.stdout, fieldnames=list(records[0]), lineterminator="\n"
    )
    writer.writeheader()
    writer.writerows(records)
