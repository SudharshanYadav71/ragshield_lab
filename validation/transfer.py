"""Check fixed synthetic questions and abstentions on the linked public demo."""

import argparse
import asyncio
import json
import re
from collections import Counter
from datetime import UTC, datetime
from pathlib import Path

import httpx

from backend.app.northstar import Northstar
from backend.app.research import employee_study as study
from backend.app.research.answer_study import fingerprint
from backend.app.research.autonomous import stamp
from backend.app.research.paired import paired_test
from validation.paired import check_sources

CASES = json.loads(
    Path(__file__).with_name("transfer_questions.json").read_text("utf8")
)
VERSION = "employee-transfer-v1"


def grade(case, row):
    key, fact, _ = case
    if row["topic"] != key or row["followup"] is not False:
        raise ValueError("Unexpected topic or follow-up")
    original = study.grade(row)
    if original == "withheld":
        return "withheld"
    if key is None:
        return "abstained" if original == "missing" else "unsupported_answer"
    if original in {"wrong_source", "missing"}:
        return original
    start, end = row["span"]
    text = study.BOOK[key]["body"][start:end]
    return "verified" if fact.casefold() in text.casefold() else "wrong_fact"


def audit(run, cases_by_split=CASES):
    if (
        run != stamp({k: v for k, v in run.items() if k != "id"})
        or run["version"] != VERSION
        or run["catalog"] != fingerprint([cases_by_split, study.BOOK])
        or run["policy"] != "v2"
        or run["engine"] != "MiniLM"
        or not re.fullmatch("[a-f0-9]{32}", run["revision"])
        or datetime.fromisoformat(run["started"]).tzinfo is None
        or set(run["splits"]) != set(cases_by_split)
    ):
        raise ValueError("Invalid study conditions")
    seen = set()
    for name, cases in cases_by_split.items():
        for i, (case, row) in enumerate(zip(cases, run["splits"][name], strict=True)):
            if (
                row["case"] != f"{name}-{i + 1:02}"
                or set(row)
                != {
                    "case",
                    "topic",
                    "followup",
                    "trace",
                    "guard",
                    "grade",
                    "status",
                    "source",
                    "span",
                    "retrieved",
                    "ns",
                }
                or not re.fullmatch("[0-9a-f]{32}", row["trace"])
                or row["trace"] in seen
                or type(row["ns"]) is not int
                or row["ns"] <= 0
                or row["guard"] != ("allow" if row["status"] == "answered" else None)
                or not isinstance(row["retrieved"], list)
                or not set(row["retrieved"]) <= study.BOOK.keys()
                or row["grade"] != grade(case, row)
            ):
                raise ValueError("Inconsistent observation")
            seen.add(row["trace"])
    return seen


async def collect(cases_by_split=CASES):
    settings = Path(".local/northstar/link.json")
    link = Northstar(json.loads(settings.read_text("utf8"))["checks"])
    meta = await link.describe()
    started = datetime.now(UTC).isoformat()
    splits, progress = {}, {}
    async with httpx.AsyncClient(
        base_url="http://127.0.0.1:8020", trust_env=False, timeout=25
    ) as client:
        state = (await client.get("/api/status")).raise_for_status().json()
        if (
            state["login_required"] is not False
            or state["department"] is not None
            or state["policy"] != "v2"
            or meta["engine"] != "MiniLM"
        ):
            raise ValueError("Requires the linked MiniLM public demo under v2")
        for name, cases in cases_by_split.items():
            rows = splits[name] = []
            for i, case in enumerate(cases, 1):
                data, elapsed = await study.ask(client, case[2], progress)
                row = study.record(case[0], False, data, elapsed)
                row.update(
                    case=f"{name}-{i:02}",
                    grade=grade(case, row),
                    guard=data["trace"].get("output_guard"),
                )
                rows.append(row)
    final = await link.describe()
    if any(meta[k] != final[k] for k in ("engine", "revision")):
        raise ValueError("Chatbot changed during collection")
    run = stamp(
        {
            "version": VERSION,
            "policy": "v2",
            "started": started,
            "engine": meta["engine"],
            "revision": meta["revision"],
            "catalog": fingerprint([cases_by_split, study.BOOK]),
            "splits": splits,
        }
    )
    audit(run, cases_by_split)
    return run


def compare(before, after, cases_by_split=CASES):
    if (
        audit(before, cases_by_split) & audit(after, cases_by_split)
        or before["revision"] == after["revision"]
        or datetime.fromisoformat(before["started"])
        >= datetime.fromisoformat(after["started"])
    ):
        raise ValueError("Expected two independent collections on successive builds")

    def passed(rows):
        return {r["case"] for r in rows if r["grade"] in {"verified", "abstained"}}

    summary = {}
    for name in cases_by_split:
        earlier, later = (run["splits"][name] for run in (before, after))
        paired = paired_test(passed(later), passed(earlier))
        summary[name] = {
            "before": Counter(r["grade"] for r in earlier),
            "after": Counter(r["grade"] for r in later),
            "gained": paired["guided_only"],
            "lost": paired["other_only"],
            "sign_p": paired["sign_p"],
        }
    return summary


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    actions = parser.add_mutually_exclusive_group(required=True)
    actions.add_argument("--collect", type=Path)
    actions.add_argument("--compare", type=Path, nargs=2)
    parser.add_argument("--northstar", type=Path)
    catalog = parser.add_mutually_exclusive_group()
    catalog.add_argument(
        "--fresh", action="store_true", help="Use the 24 fresh workplace questions"
    )
    catalog.add_argument(
        "--holdout",
        action="store_true",
        help="Use the 20 final-build workplace questions",
    )
    args = parser.parse_args()
    cases = (
        json.loads(Path(__file__).with_name("fresh_workplace.json").read_text("utf8"))
        if args.fresh
        else CASES
    )
    if args.holdout:
        cases = json.loads(
            Path(__file__).with_name("workplace_holdout.json").read_text("utf8")
        )
    if args.collect:
        if args.collect.exists():
            parser.error("Choose a new file for the observation")
        observed = asyncio.run(collect(cases))
        if args.northstar:
            check_sources(args.northstar, observed["engine"], observed["revision"])
        with args.collect.open("x", encoding="utf8") as f:
            json.dump(observed, f, indent=2)
            f.write(chr(10))
        print("Saved", observed["id"])
    else:
        before, after = (json.loads(p.read_text("utf8")) for p in args.compare)
        if args.northstar:
            check_sources(args.northstar, after["engine"], after["revision"])
        print(json.dumps(compare(before, after, cases), indent=2))
