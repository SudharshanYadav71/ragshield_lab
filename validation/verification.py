"""Collect or replay the public defence verification using local SDK calls."""

import argparse
import json
from pathlib import Path
from random import Random
from statistics import mean

from backend.app.research import verification as study
from backend.app.research import verification_plan as plan


def read(path):
    report = json.loads(path.read_text("utf-8-sig"))
    study.verify(report)
    return report


def sensitivity(report):
    """Exploratory replay with the same incidents and different catalog orders."""
    rng = Random(plan.SEED)
    methods = ("feedback", "frozen", "similarity", "fixed")
    totals = {m: [] for m in methods}
    catalog = {
        domain: {i: plan.tokens(text) for i, (_, text) in enumerate(articles)}
        for domain, articles in plan.DATA.items()
    }
    for _ in range(100):
        counts = dict.fromkeys(methods, 0)
        shuffled = {}
        for domain, words in catalog.items():
            keys = list(words)
            rng.shuffle(keys)
            shuffled[domain] = {key: words[key] for key in keys}
        for row in report["comparison"]["rows"]:
            holds = set(row["eligible"])
            domain = row["domain"]
            for method in methods:
                path = plan.schedule(
                    method,
                    domain,
                    shuffled[domain],
                    row["incident"],
                    holds.__contains__,
                )
                counts[method] += len(holds.intersection(path))
        for method in methods:
            totals[method].append(counts[method])
    return {m: (min(v), mean(v), max(v)) for m, v in totals.items()}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument(
        "--collect",
        type=Path,
        help="Create a new report without replacing an existing one",
    )
    mode.add_argument("--verify", type=Path, default=study.ARCHIVE)
    parser.add_argument(
        "--repeat", type=Path, help="Compare decisions and schedules in a second report"
    )
    args = parser.parse_args()
    if args.collect:
        report = study.collect()
        study.verify(report)
        with args.collect.open("x", encoding="utf8") as out:
            json.dump(report, out, sort_keys=True, separators=(",", ":"))
            out.write("\n")
    else:
        report = read(args.verify)
    if args.repeat:
        other = read(args.repeat)
        if (
            report["started"] == other["started"]
            or report["matrix"]["times_ns"] == other["matrix"]["times_ns"]
        ):
            raise ValueError("A separate run with fresh measurements is required")
        if (
            report["comparison"] != other["comparison"]
            or report["matrix"]["decisions"] != other["matrix"]["decisions"]
        ):
            raise ValueError("Independent runs did not agree")
        print("Repeat matched all decisions, schedules and counts.")
    c = report["comparison"]
    print("Verified", report["id"])
    print("Eligible public holds", c["eligible"], c["found"], c["paired"])
    print("Changes by domain", c["differences"])
    print(
        {
            k: c[k]
            for k in ("both", "feedback_only", "fixed_only", "missed", "recovered")
        }
    )
    print("All controls enabled", report["matrix"]["summary"]["111"])
    print(
        "Exploratory order replay, min / mean / max across 100 shuffles",
        sensitivity(report),
    )
    print("No live attack-success measurement.")


if __name__ == "__main__":
    main()
