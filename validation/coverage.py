"""Collect or verify the matched, isolated SDK comparison."""

import argparse
import json
from pathlib import Path

from backend.app.research import coverage, coverage_quotes
from validation.paired import check_sources


def compare_repeat(report, path):
    repeat = json.loads(path.read_text("utf-8-sig"))
    coverage.verify(repeat)
    if (
        report["started"] == repeat["started"]
        or report["rows"] != repeat["rows"]
        or report["matrix"]["cells"] != repeat["matrix"]["cells"]
        or report["summary"] != repeat["summary"]
    ):
        raise ValueError("Expected a separate repeat with matching observations")
    return repeat["id"]


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--collect", type=Path)
    mode.add_argument("--verify", type=Path, default=coverage.ARCHIVE)
    parser.add_argument(
        "--repeat", type=Path, help="Check a separate repeat against this run"
    )
    parser.add_argument(
        "--northstar",
        type=Path,
        help="Also verify the source revision of the protected sample",
    )
    args = parser.parse_args()
    if args.collect:
        report = coverage.collect()
        coverage.verify(report, rerun=False)
        with args.collect.open("x", encoding="utf8") as out:
            json.dump(report, out, separators=(",", ":"))
            out.write("\n")
    else:
        report = json.loads(args.verify.read_text("utf-8-sig"))
        coverage.verify(report)
    print(json.dumps(report["summary"]))
    print(json.dumps(report["matrix"]["summary"]))
    if args.repeat:
        print("Matched repeat", compare_repeat(report, args.repeat))
    sample = json.loads(coverage_quotes.SAMPLE.read_text("utf8"))
    if args.northstar:
        check_sources(args.northstar, "MiniLM", sample["revision"])
    print(json.dumps(coverage_quotes.compare(sample)))
