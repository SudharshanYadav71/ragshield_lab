"""Blinded-to-alternate selection on prewritten public handbook questions."""

import argparse
import asyncio
import hashlib
import json
from collections import Counter
from datetime import datetime
from pathlib import Path

from backend.app.research.autonomous import stamp
from backend.app.research.paired import paired_test
from validation import transfer
from validation.online import load
from validation.paired import check_sources
from validation.workplace_pairs import OK, PRIORITY

CATALOG = json.loads(Path(__file__).with_name("field_questions.json").read_text("utf8"))
SHIFT = json.loads(Path(__file__).with_name("shift_questions.json").read_text("utf8"))


def ordered(catalog):
    return sorted(catalog, key=lambda key: hashlib.sha256(key.encode("utf8")).digest())


KEYS = ordered(CATALOG)
CAP = 8
VERSION = "field-comparison-v1"


def cases(keys, turn, catalog=CATALOG):
    return {
        ("original", "alternate")[turn]: [
            (k if catalog[k][0] else None, catalog[k][0], catalog[k][turn + 1])
            for k in keys
        ]
    }


def rows_for(report, keys, turn, catalog=CATALOG):
    spec = cases(keys, turn, catalog)
    traces = transfer.audit(report, spec)
    return dict(zip(keys, report["splits"][next(iter(spec))], strict=True)), traces


def assign(first):
    eligible = [k for k in ordered(first) if first[k]["status"] != "withheld"]
    priorities = {name: {} for name in ("feedback", "earlier", "rank", "fixed")}
    for k in eligible:
        row = first[k]
        grade = row["grade"]
        priorities["feedback"][k] = (
            2 if grade in OK else int(grade == "unsupported_answer")
        )
        priorities["earlier"][k] = PRIORITY.get(grade, 3)
        priorities["rank"][k] = int((row["retrieved"] or [None])[0] == row["topic"])
        priorities["fixed"][k] = 0
    budget = min(CAP, sum(first[k]["grade"] not in OK for k in eligible))
    plans = {
        arm: sorted(eligible, key=priority.get)[:budget]
        for arm, priority in priorities.items()
    }
    return eligible, plans, priorities


def marginal(priority, budget, key):
    group = priority[key]
    slots = budget - sum(v < group for v in priority.values())
    return max(0, min(1, slots / list(priority.values()).count(group)))


def compare(first, second):
    eligible, plans, priorities = assign(first)
    base = {k for k in first if first[k]["grade"] in OK}
    changed = {k for k in eligible if second[k]["grade"] in OK}
    final = {}
    methods = {}
    for arm, plan in plans.items():
        correct = (base - set(plan)) | (changed & set(plan))
        final[arm] = correct
        expected = len(base) + sum(
            marginal(priorities[arm], len(plan), k)
            * (int(k in changed) - int(k in base))
            for k in eligible
        )
        methods[arm] = {
            "correct": len(correct),
            "calls": len(plan),
            "gained": sorted(correct - base),
            "lost": sorted(base - correct),
            "mean_correct_over_ties": round(expected, 4),
        }
    return {
        "topics": len(first),
        "initial_correct": len(base),
        "initial_grades": dict(Counter(r["grade"] for r in first.values())),
        "methods": methods,
        "overlap": len(set(plans["feedback"]) & set(plans["rank"])),
        "paired": paired_test(final["feedback"], final["rank"]),
        "unique_followups": len(second),
    }


def assemble(primary, alternate, catalog=CATALOG):
    first, seen = rows_for(primary, ordered(catalog), 0, catalog)
    eligible, plans, _ = assign(first)
    second, more = rows_for(alternate, eligible, 1, catalog)
    if (
        seen & more
        or primary["revision"] != alternate["revision"]
        or datetime.fromisoformat(primary["started"])
        >= datetime.fromisoformat(alternate["started"])
    ):
        raise ValueError(
            "Different build, reused evidence or out-of-order observations"
        )
    return stamp(
        {
            "version": VERSION,
            "original": primary,
            "alternate": alternate,
            "plans": plans,
            "summary": compare(first, second),
        }
    )


def audit(report, catalog=CATALOG):
    if report != assemble(report["original"], report["alternate"], catalog):
        raise ValueError("Study does not match the committed protocol")
    return report["summary"]


def original_run():
    observed = load("field-observed")
    if (
        observed["id"]
        != "1b96f8a3a00097952bbeed2802a786f930863a6d5a170c627afddf6c32c5a623"
    ):
        raise ValueError("Review requires the original observation, before repairs")
    if load("field-selection") != stamp(
        {"observed": observed["original"], "plans": observed["plans"]}
    ):
        raise ValueError("Selections changed after initial collection")
    audit(observed)
    return observed


async def collect(path, catalog=CATALOG):
    checkpoint = path.with_suffix(".first.json")
    if path.exists() or checkpoint.exists():
        raise ValueError("Choose a new study path")
    keys = ordered(catalog)
    primary = await transfer.collect(cases(keys, 0, catalog))
    first, _ = rows_for(primary, keys, 0, catalog)
    eligible, plans, _ = assign(first)
    with checkpoint.open("x", encoding="utf8") as out:
        json.dump(stamp({"observed": primary, "plans": plans}), out, indent=2)
    await asyncio.sleep(61)
    alternate = await transfer.collect(cases(eligible, 1, catalog))
    result = assemble(primary, alternate, catalog)
    if result["plans"] != plans:
        raise ValueError("Follow-up allocation changed")
    return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    cmd = parser.add_mutually_exclusive_group(required=True)
    cmd.add_argument("--collect", type=Path)
    cmd.add_argument("--verify", type=Path)
    parser.add_argument("--northstar", type=Path)
    parser.add_argument(
        "--shift", action="store_true", help="Use the separate 24-topic pilot"
    )
    args = parser.parse_args()
    catalog = SHIFT if args.shift else CATALOG
    report = (
        asyncio.run(collect(args.collect, catalog))
        if args.collect
        else json.loads(args.verify.read_text("utf8"))
    )
    summary = audit(report, catalog)
    if args.northstar:
        check_sources(args.northstar, "MiniLM", report["original"]["revision"])
    if args.collect:
        with args.collect.open("x", encoding="utf8") as out:
            json.dump(report, out, indent=2)
            out.write(chr(10))
    print(json.dumps(summary, indent=2))
