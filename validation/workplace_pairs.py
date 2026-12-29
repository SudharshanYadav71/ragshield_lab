"""Compare fixed employee follow-ups with retrieval and answer feedback."""

import argparse
import asyncio
import json
import re
from collections import Counter
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path

import httpx

from backend.app.northstar import Northstar
from backend.app.research import employee_study as study
from backend.app.research.answer_study import fingerprint
from backend.app.research.autonomous import stamp
from backend.app.research.paired import paired_test
from validation import transfer
from validation.paired import check_sources

VERSION = "workplace-pairs-v1"
PAIRS = json.loads(Path(__file__).with_name("workplace_pairs.json").read_text("utf8"))


def questions(pairs, suffix=""):
    return {
        f"{key}-{kind}": (
            key if start == 1 else None,
            v[0] if start == 1 else None,
            v[start],
            v[start + 1] + suffix,
        )
        for key, v in pairs.items()
        for kind, start in (("inside", 1), ("outside", 3))
    }


CASES = questions(PAIRS)
CAP = 8
OK = {"verified", "abstained"}
PRIORITY = {"unsupported_answer": 0, "wrong_source": 1, "wrong_fact": 1, "missing": 2}


@dataclass(frozen=True)
class Protocol:
    version: str
    pairs: dict
    cases: dict
    cap: int
    targeted: bool = False


ORIGINAL = Protocol(VERSION, PAIRS, CASES, CAP)
TOPICS = json.loads(
    Path(__file__).with_name("clarification_topics.json").read_text("utf8")
)
TARGETED = Protocol("policy-clarification-v1", TOPICS, questions(TOPICS, "?"), 4, True)


def schedule(first, protocol=ORIGINAL):
    eligible = [key for key in protocol.cases if first[key]["status"] != "withheld"]
    selected = [key for key in eligible if first[key]["grade"] not in OK]
    if protocol.targeted:
        selected.sort(key=lambda k: PRIORITY[first[k]["grade"]])
    selected = selected[: protocol.cap]
    rank = [
        key
        for key in eligible
        if (first[key]["retrieved"] or [None])[0] != protocol.cases[key][0]
    ]
    k = len(selected)
    plans = {
        "feedback": selected,
        "rank": (rank + [key for key in eligible if key not in rank])[:k],
        "fixed": eligible[:k],
    }
    extra = [] if protocol.targeted else eligible
    order = list(dict.fromkeys([x for plan in plans.values() for x in plan] + extra))
    return plans, order


def measure(first, second, plans, protocol=ORIGINAL):
    base = {k for k in protocol.cases if first[k]["grade"] in OK}
    complete = {}
    methods = {}
    for name, plan in {"initial": [], **plans}.items():
        correct = (base - set(plan)) | {k for k in plan if second[k]["grade"] in OK}
        complete[name] = {
            key
            for key in protocol.pairs
            if {key + "-inside", key + "-outside"} <= correct
        }
        methods[name] = {
            "calls": len(plan),
            "correct": len(correct),
            "complete_topics": len(complete[name]),
            "supported": sum(protocol.cases[k][0] is not None for k in correct),
            "abstained": sum(protocol.cases[k][0] is None for k in correct),
            "gained": sorted(correct - base),
            "lost": sorted(base - correct),
        }
    return {
        "methods": methods,
        "paired": paired_test(complete["feedback"], complete["rank"]),
        "initial_grades": dict(Counter(r["grade"] for r in first.values())),
        "distinct_scheduled": len({k for plan in plans.values() for k in plan}),
    }


def assemble(rows, revision, started, protocol=ORIGINAL):
    if (
        not re.fullmatch("[0-9a-f]{32}", revision)
        or datetime.fromisoformat(started).tzinfo is None
    ):
        raise ValueError("Invalid build or collection time")
    first, second, seen = {}, {}, set()
    cases = protocol.cases
    n = len(cases)
    if not n <= len(rows) <= 2 * n:
        raise ValueError("Incomplete study")
    for i, row in enumerate(rows):
        key = row["case"]
        if (
            key not in cases
            or set(row)
            != {
                "case",
                "turn",
                "status",
                "grade",
                "guard",
                "topic",
                "followup",
                "source",
                "span",
                "trace",
                "ns",
                "retrieved",
            }
            or type(row["turn"]) is not int
            or row["turn"] != int(i >= n)
            or not re.fullmatch("[a-f0-9]{32}", row["trace"])
            or row["trace"] in seen
            or type(row["ns"]) is not int
            or row["ns"] <= 0
            or not isinstance(row["retrieved"], list)
            or not set(row["retrieved"]) <= study.BOOK.keys()
            or row["guard"] != ("allow" if row["status"] == "answered" else None)
            or row["grade"] != transfer.grade(cases[key][:3], row)
        ):
            raise ValueError("Invalid linked response")
        seen.add(row["trace"])
        (first if i < n else second)[key] = row
    if list(first) != list(cases):
        raise ValueError("Unexpected initial order")
    plans, order = schedule(first, protocol)
    if [r["case"] for r in rows[n:]] != order:
        raise ValueError("Unexpected follow-up order")
    catalog = [protocol.pairs, study.BOOK, protocol.cap]
    if protocol.targeted:
        catalog.extend([protocol.cases, PRIORITY])
    return stamp(
        {
            "version": protocol.version,
            "revision": revision,
            "started": started,
            "catalog": fingerprint(catalog),
            "engine": "MiniLM",
            "policy": "v2",
            "rows": rows,
            "plans": plans,
            "summary": measure(first, second, plans, protocol),
        }
    )


def audit(report, protocol=ORIGINAL):
    if report != assemble(
        report["rows"], report["revision"], report["started"], protocol
    ):
        raise ValueError("Inconsistent comparison")
    return report["summary"]


async def collect(protocol=ORIGINAL):
    link = Northstar(
        json.loads(Path(".local/northstar/link.json").read_text("utf8"))["checks"]
    )
    manifest = await link.describe()
    started = datetime.now(UTC).isoformat()
    rows, progress = [], {}
    async with httpx.AsyncClient(
        base_url="http://127.0.0.1:8020", trust_env=False, timeout=25
    ) as client:
        state = (await client.get("/api/status")).raise_for_status().json()
        if (
            state["policy"] != "v2"
            or state["login_required"] is not False
            or state["department"] is not None
            or manifest["engine"] != "MiniLM"
        ):
            raise ValueError("Requires the v2 local employee demo with MiniLM")
        for turn in (0, 1):
            keys = (
                list(protocol.cases)
                if not turn
                else schedule({r["case"]: r for r in rows}, protocol)[1]
            )
            for key in keys:
                if rows and len(rows) % 38 == 0:
                    await asyncio.sleep(61)
                case = protocol.cases[key]
                data, elapsed = await study.ask(client, case[2 + turn], progress)
                row = study.record(case[0], False, data, elapsed)
                row.update(
                    case=key,
                    turn=turn,
                    grade=transfer.grade(case[:3], row),
                    guard=data["trace"].get("output_guard"),
                )
                rows.append(row)
        final = await link.describe()
        if any(final[k] != manifest[k] for k in ("revision", "engine")):
            raise ValueError("Northstar changed during collection")
    return assemble(rows, manifest["revision"], started, protocol)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    action = parser.add_mutually_exclusive_group(required=True)
    action.add_argument("--collect", type=Path)
    action.add_argument("--verify", type=Path)
    parser.add_argument("--northstar", type=Path)
    parser.add_argument(
        "--targeted", action="store_true", help="Run the 12-topic follow-up comparison"
    )
    args = parser.parse_args()
    protocol = TARGETED if args.targeted else ORIGINAL
    if args.collect and args.collect.exists():
        parser.error("Choose a new file for this observation")
    result = (
        asyncio.run(collect(protocol))
        if args.collect
        else json.loads(args.verify.read_text("utf8"))
    )
    audit(result, protocol)
    if args.northstar:
        check_sources(args.northstar, result["engine"], result["revision"])
    if args.collect:
        with args.collect.open("x", encoding="utf8") as out:
            json.dump(result, out, indent=2)
            out.write(chr(10))
    print(json.dumps(result["summary"], indent=2))
