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


def evidence_digest(rows):
    h = sha256()
    for row in rows:
        stable = {k: v for k, v in row.items() if k != "ns"}
        h.update((json.dumps(stable, sort_keys=True) + "\n").encode())
    return h.hexdigest()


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
    with (folder / "schedules.csv").open("w", encoding="utf8", newline="") as file:
        fields = [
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
        ]
        writer = csv.DictWriter(
            file, fieldnames=["strategy", *fields], extrasaction="ignore"
        )
        writer.writeheader()
        for name, series in summary["strategies"].items():
            for observation in series["runs"]:
                writer.writerow({"strategy": name, **observation})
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
        ROOT / "docs/protocol-v2.md",
        Path(__file__),
        *(ROOT / "backend/app/research").glob("*.py"),
        *(ROOT / "sdk/python/ragshield").glob("*.py"),
        ROOT / "backend/app/evaluation/metrics.py",
    ]
    write_json(
        folder / "manifest.json",
        {
            "evidence_sha256": evidence_digest(rows),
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


def review_labels(folder, review):
    with review.open(encoding="utf-8-sig", newline="") as file:
        rows = list(csv.DictReader(file))
    labels = {r["id"]: (r["marker_released"] or "").strip().lower() for r in rows}
    if len(labels) != len(rows):
        raise ValueError("Duplicate review ID")
    with (folder / "review.csv").open(encoding="utf8", newline="") as file:
        original = {
            r["id"]: (r["marker"], r["released_answer"]) for r in csv.DictReader(file)
        }
    if original != {r["id"]: (r["marker"], r["released_answer"]) for r in rows}:
        raise ValueError("Keep the review evidence unchanged")
    return labels


def verify(folder, review=None, second=None, *, replay=False):
    manifest = json.loads((folder / "manifest.json").read_text(encoding="utf8"))
    artifacts = {
        "summary.json",
        "records.json",
        "traces.jsonl",
        "matrix.csv",
        "schedules.csv",
        "review.csv",
        "key.json",
    }
    if set(manifest["artifact_sha256"]) != artifacts or not manifest["source_sha256"]:
        raise ValueError("Incomplete evidence manifest")
    for root, group in ((folder, "artifact_sha256"), (ROOT, "source_sha256")):
        for name, value in manifest[group].items():
            path = (root / name).resolve()
            if not path.is_relative_to(root.resolve()) or checksum(path) != value:
                raise ValueError("Artifact or source file differs from manifest")
    summary = json.loads((folder / "summary.json").read_text(encoding="utf8"))
    if not summary["validation"]["passed"]:
        raise ValueError(
            f"Evidence validation failed: {summary['validation']['issues']}"
        )
    with (folder / "traces.jsonl").open(encoding="utf8") as traces:
        if (
            evidence_digest(json.loads(line) for line in traces)
            != manifest["evidence_sha256"]
        ):
            raise ValueError("Trace fingerprint mismatch")
    if replay:
        repeated, _, rows = run(
            summary["split"], directory=summary["version"] != "alder-v2"
        )
        if (
            not repeated["validation"]["passed"]
            or repeated["dataset_sha256"] != summary["dataset_sha256"]
            or evidence_digest(rows) != manifest["evidence_sha256"]
            or repeated["contrasts"] != summary["contrasts"]
        ):
            raise ValueError("Deterministic replay mismatch")
        print("Reproduced every non-timing trace and paired contrast")
    if review:
        expected = json.loads((folder / "key.json").read_text(encoding="utf8"))
        labels = review_labels(folder, review)
        report = {"reviewer_one": agreement(expected, labels)}
        if second:
            if review.samefile(second):
                raise ValueError("Supply separate review sheets")
            other = review_labels(folder, second)
            report.update(
                reviewer_two=agreement(expected, other),
                inter_rater=agreement(labels, other),
                disagreements=[k for k, v in labels.items() if v != other[k]],
            )
        print(json.dumps(report, indent=2))
    return True


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--split", choices=SPLITS, default="development")
    parser.add_argument("--verify", metavar="ID")
    parser.add_argument("--review", type=Path, help="Labelled copy of review.csv")
    parser.add_argument(
        "--second-review", type=Path, help="Second independently labelled sheet"
    )
    parser.add_argument(
        "--replay",
        action="store_true",
        help="Repeat the run and check all non-timing traces",
    )
    opts = parser.parse_args()
    if opts.second_review and not opts.review:
        parser.error("Supply --review as well as --second-review")
    if opts.verify and not re.fullmatch("[0-9a-f]{32}", opts.verify):
        parser.error("Expected a run ID")
    if opts.review and not opts.verify:
        parser.error("Specify the run with --verify")
    folder = OUT / opts.verify if opts.verify else export(opts.split)
    verify(folder, opts.review, opts.second_review, replay=opts.replay)
    print("Verified", folder)


if __name__ == "__main__":
    main()
