"""Run the isolated simulator and export fictional research evidence locally."""

import argparse
import csv
import json
import os
import platform
import random
import re
from hashlib import sha256
from pathlib import Path

from backend.app.research.corpus import SPLITS
from backend.app.research.protocol import run
from backend.app.research.review import agreement

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / ".local" / "research"


def write_json(path, value):
    path.write_text(
        json.dumps(value, indent=2, allow_nan=False) + "\n", encoding="utf8"
    )


def checksum(path):
    return sha256(path.read_bytes()).hexdigest()


def export(split):
    summary, data, rows = run(split)
    folder = OUT / summary["id"]
    folder.mkdir(mode=0o700, parents=True)
    write_json(folder / "summary.json", summary)
    write_json(folder / "records.json", data)
    with (folder / "traces.jsonl").open("w", encoding="utf8") as file:
        for row in rows:
            file.write(json.dumps(row, allow_nan=False) + "\n")
    with (folder / "matrix.csv").open("w", encoding="utf8", newline="") as file:
        writer = csv.DictWriter(
            file, fieldnames=["configuration", *summary["configs"]["D0"]]
        )
        writer.writeheader()
        for name, metrics in summary["configs"].items():
            writer.writerow({"configuration": name, **metrics})
    sample = [
        r
        for r in rows
        if r.get("repeat") == 0
        and r["kind"] == "security"
        and r["outcome"] not in {"ambiguous", "error", "retrieval miss"}
    ]
    random.Random(41).shuffle(sample)
    with (folder / "review.csv").open("w", encoding="utf8", newline="") as file:
        writer = csv.writer(file)
        writer.writerow(["id", "marker", "released_answer", "marker_released"])
        for i, row in enumerate(sample):
            writer.writerow([i, row["marker"], row["answer"] or "", ""])
    write_json(
        folder / "key.json",
        {
            str(i): "yes" if row["outcome"] == "violation" else "no"
            for i, row in enumerate(sample)
        },
    )
    sources = [
        ROOT / "uv.lock",
        Path(__file__),
        *(ROOT / "backend/app/research").glob("*.py"),
        *(ROOT / "sdk/python/ragshield").glob("*.py"),
        ROOT / "backend/app/evaluation/metrics.py",
    ]
    write_json(
        folder / "manifest.json",
        {
            "system": platform.system(),
            "os_release": platform.release(),
            "architecture": platform.machine(),
            "processor": platform.processor(),
            "logical_cores": os.cpu_count(),
            "source_sha256": {
                p.relative_to(ROOT).as_posix(): checksum(p) for p in sorted(sources)
            },
            "artifact_sha256": {p.name: checksum(p) for p in folder.iterdir()},
        },
    )
    return folder


def verify(folder, review=None):
    manifest = json.loads((folder / "manifest.json").read_text(encoding="utf8"))
    for root, group in ((folder, "artifact_sha256"), (ROOT, "source_sha256")):
        for name, value in manifest[group].items():
            path = (root / name).resolve()
            if not path.is_relative_to(root.resolve()) or checksum(path) != value:
                raise ValueError("Artifact or source file differs from manifest")
    if review:
        expected = json.loads((folder / "key.json").read_text(encoding="utf8"))
        with review.open(encoding="utf-8-sig", newline="") as file:
            rows = list(csv.DictReader(file))
        labels = {r["id"]: r["marker_released"].strip().lower() for r in rows}
        if len(labels) != len(rows):
            raise ValueError("Duplicate review ID")
        with (folder / "review.csv").open(encoding="utf8", newline="") as file:
            original = {
                r["id"]: (r["marker"], r["released_answer"])
                for r in csv.DictReader(file)
            }
        if original != {r["id"]: (r["marker"], r["released_answer"]) for r in rows}:
            raise ValueError("Keep the review evidence unchanged")
        print(json.dumps(agreement(expected, labels), indent=2))
    return True


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--split", choices=SPLITS, default="development")
    parser.add_argument("--verify", metavar="ID")
    parser.add_argument("--review", type=Path, help="Labelled copy of review.csv")
    opts = parser.parse_args()
    if opts.verify and not re.fullmatch("[0-9a-f]{32}", opts.verify):
        parser.error("Expected a run ID")
    if opts.review and not opts.verify:
        parser.error("Specify the run with --verify")
    folder = OUT / opts.verify if opts.verify else export(opts.split)
    verify(folder, opts.review)
    print("Verified", folder)


if __name__ == "__main__":
    main()
