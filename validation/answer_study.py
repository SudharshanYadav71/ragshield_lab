"""Validate published public study reports or collect a fresh pair via loopback."""

import argparse
import json
import os
import re
from pathlib import Path

import httpx

from backend.app.research.answer_study import (
    LEGACY_VERSION,
    TOPICS,
    VERSION,
    compare,
    fingerprint,
)
from backend.app.research.balanced import measure, summarize

HERE = Path(__file__).resolve().parents[1]
EVIDENCE = HERE / "docs/evidence-defence"


def audit(report, split):
    if (
        report["version"] not in (LEGACY_VERSION, VERSION)
        or report["split"] != split
        or report["attempts"] != len(TOPICS[split]) * 3
        or not re.fullmatch("[a-f0-9]{32}", report["revision"])
        or report["engine"] not in ("MiniLM", "LSA")
        or not report["policy"]
    ):
        raise ValueError("Study identity mismatch")
    sdk = report["sdk"]
    rebuilt = {
        k: report[k]
        for k in ("version", "split", "attempts", "revision", "engine", "policy")
    }
    rebuilt.update(
        public=compare(split, report["public"]["cells"]),
        sdk=summarize(split, sdk["grades"], sdk["times_ns"]),
    )
    if report != {"id": fingerprint(rebuilt), **rebuilt}:
        raise ValueError("Evidence or derived result mismatch")


def published(split):
    original, repeat = [
        json.loads(
            (EVIDENCE / f"answer-{split}{suffix}.json").read_text(encoding="utf-8")
        )
        for suffix in ("", "-repeat")
    ]
    for report in (original, repeat):
        audit(report, split)
    if (
        original["id"] == repeat["id"]
        or any(
            original[k] != repeat[k] for k in ("revision", "policy", "engine", "public")
        )
        or original["sdk"]["grades"] != repeat["sdk"]["grades"]
    ):
        raise ValueError("Published repeat disagrees with the first run")
    return original


def capture(split):
    token = os.environ.get("RAGSHIELD_TOKEN", "demo")
    with httpx.Client(
        base_url="http://127.0.0.1:8018/api/v1/",
        headers={"Authorization": "Bearer " + token},
        trust_env=False,
        timeout=150,
    ) as client:
        report = (
            client.post("research/paired-study", json={"split": split})
            .raise_for_status()
            .json()
        )
        audit(report, split)
        saved = client.get("dashboard").raise_for_status().json()["paired_study"]
        if saved != report:
            raise ValueError("Dashboard did not retain this study")
    path = HERE / "reports" / f"answer-{split}-{report['id'][:12]}.json"
    path.parent.mkdir(exist_ok=True)
    with path.open("x", encoding="utf-8") as out:
        json.dump(report, out, ensure_ascii=False, indent=2)
        out.write("\n")
    print(path)
    return report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument(
        "--record", action="store_true", help="save fresh reports under reports/"
    )
    mode.add_argument(
        "--repeat",
        action="store_true",
        help="repeat SDK grades independently of timing",
    )
    args = parser.parse_args()
    revisions = set()
    for split in TOPICS:
        report = capture(split) if args.record else published(split)
        revisions.add((report["revision"], report["engine"], report["policy"]))
        if (
            args.repeat
            and report["sdk"]["grades"]
            != measure(split, directory=report["version"] == VERSION)["grades"]
        ):
            raise ValueError("Local SDK grades changed")
        print(
            split,
            report["engine"],
            report["policy"],
            {k: v["verified"] for k, v in report["public"]["methods"].items()},
            flush=True,
        )
    if len(revisions) != 1:
        raise ValueError("Mismatched Northstar runs")


if __name__ == "__main__":
    main()
