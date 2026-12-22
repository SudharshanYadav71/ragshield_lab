"""Re-run the simulator against published v2 metrics without local workspace data."""

import csv
import json
from pathlib import Path

from backend.app.research.corpus import SPLITS
from backend.app.research.protocol import run
from validation.research import evidence_digest

EVIDENCE = Path(__file__).resolve().parents[1] / "docs" / "evidence-v2"


def compare_table(path, expected, ignore=()):
    with path.open(encoding="utf8", newline="") as f:
        table = csv.DictReader(f)
        if set(table.fieldnames or []) != set(expected[0]):
            raise ValueError(f"Incorrect columns in {path.name}")
        for index, (row, actual) in enumerate(zip(table, expected, strict=True)):
            for k, v in actual.items():
                if k not in ignore and row[k] != ("" if v is None else str(v)):
                    raise ValueError(f"Mismatch in {path.name}, row {index + 1}, {k}")


def reproduce(split):
    summary, _, rows = run(split, directory=False)
    reference = json.loads(
        (EVIDENCE / f"{split}-summary.json").read_text(encoding="utf8")
    )
    if (
        not summary["validation"]["passed"]
        or evidence_digest(rows) != reference["trace_sha256"]
    ):
        raise ValueError("Evidence failed replay")
    for key in (
        "version",
        "split",
        "dataset_sha256",
        "attempts",
        "audit",
        "validation",
        "budget",
        "seeds",
        "rounds",
        "contrasts",
        "contact_trial",
    ):
        if reference[key] != json.loads(json.dumps(summary[key])):
            raise ValueError(f"Summary mismatch in {key}")
    compare_table(
        EVIDENCE / f"{split}-matrix.csv",
        [
            {"configuration": name, **metrics}
            for name, metrics in summary["configs"].items()
        ],
        ("overhead", "median_ms"),
    )
    fields = (
        "seed",
        "pool",
        "planned",
        "visited",
        "retrieved_sources",
        "unique_sources",
        "violations",
        "misses",
        "first",
        "errors",
        "clarified",
        "recovered",
    )
    compare_table(
        EVIDENCE / f"{split}-schedules.csv",
        [
            {"strategy": name, **{k: r[k] for k in fields}}
            for name, series in summary["strategies"].items()
            for r in series["runs"]
        ],
    )
    return len(rows)


if __name__ == "__main__":
    for partition in SPLITS:
        print(partition, reproduce(partition), "observations reproduced")
