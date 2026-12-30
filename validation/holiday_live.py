"""Check three synthetic public facts through Northstar's strict OpenRouter route."""

import argparse
import asyncio
import json
import re
from datetime import UTC, datetime
from pathlib import Path
from time import perf_counter_ns

import httpx

from backend.app.northstar import Northstar
from backend.app.research.answer_study import fingerprint
from backend.app.research.autonomous import stamp
from backend.app.research.employee_study import BOOK
from validation import transfer
from validation.paired import check_sources
from validation.two_details import verify_range
from validation.workplace_pairs import CASES

QUESTIONS = [
    CASES["holidays-inside"][:3],
    ("equipment", "3 business days", "How long does a standard laptop request take?"),
    ("commute", "$90", "How much can I claim for public transit each month?"),
]
CATALOG = fingerprint([QUESTIONS, BOOK])


def grade(row, case):
    if row["http"] != 200:
        if (
            row.keys() != {"http", "ns", "wait"}
            or row["http"] not in range(400, 600)
            and row["http"] != 0
        ):
            raise ValueError("Invalid failure")
        return "unavailable"
    if (
        set(row) != {"http", "topic", "ns", "followup", "trace", "pipeline", "guard", "retrieved",
                     "status", "model", "mode", "policy", "source", "span", "fallback"}
        or row["mode"] != "openrouter"
        or row["policy"] != "v2"
        or not re.fullmatch(r"[a-f0-9]{32}", row["trace"])
        or row["model"] == "extractive-v1"
        or row["fallback"] is not False
        or not isinstance(row["retrieved"], list)
        or not set(row["retrieved"]) <= BOOK.keys()
        or row["status"] == "answered"
        and (
            not re.fullmatch(r"[\w.-]+/[\w.:-]{1,125}", row["model"] or "",re.ASCII)
            or row["guard"] != "allow"
            or row["pipeline"] != "approved_answer"
        )
    ):
        raise ValueError("Expected a strict v2 model result")
    return transfer.grade(case, row)


def verify(run):
    if (
        run["catalog"] != CATALOG
        or run["version"] not in {"public-model-v1", "public-model-v2"}
        or not re.fullmatch("[a-f0-9]{32}", run["revision"])
        or datetime.fromisoformat(run["started"]).tzinfo is None
        or stamp({k: v for k, v in run.items() if k != "id"}) != run
    ):
        raise ValueError("Invalid provider evidence")
    seen = set()
    outcomes = []
    for item, case in zip(run["rows"], QUESTIONS, strict=True):
        if outcomes and outcomes[-1] in {"skipped","unavailable"} and "skipped" not in item:
            raise ValueError("A failed sequence must stop")
        if "skipped" in item:
            if (
                not outcomes
                or outcomes[-1] not in {"unavailable", "skipped"}
                or item != {"skipped": True}
            ):
                raise ValueError("Unexpected skip")
            outcomes.append("skipped")
            continue
        if type(item["ns"]) is not int or item["ns"] <= 0:
            raise ValueError("Missing latency")
        if item.get("trace"):
            if item["trace"] in seen:
                raise ValueError("Duplicate answer")
            seen.add(item["trace"])
        if run["version"] == "public-model-v2" and item["http"] == 200:
            item = item.copy()
            if "range" not in item:
                raise ValueError("Missing citation check")
            proof = item.pop("range")
            if item["status"] == "answered":
                verify_range(item["source"], item["span"], proof)
            elif proof is not None:
                raise ValueError("Unexpected quotation on a withheld answer")
        outcomes.append(grade(item, case))
    return outcomes


async def collect():
    link = Northstar(
        json.loads(Path(".local/northstar/link.json").read_text("utf8"))["checks"]
    )
    meta = await link.describe()
    started = datetime.now(UTC).isoformat()
    rows = []
    async with httpx.AsyncClient(
        base_url="http://127.0.0.1:8020", trust_env=False, timeout=55
    ) as client:
        state = (await client.get("/api/status")).raise_for_status().json()
        if (
            state["policy"] != "v2"
            or state["login_required"]
            or state["department"] is not None
            or not state["openrouter"]
            or meta["engine"] != "MiniLM"
        ):
            raise ValueError("Requires the linked public demo with OpenRouter")
        for case in QUESTIONS:
            key, _, question = case
            start = perf_counter_ns()
            try:
                r = await client.post(
                    "/api/chat",
                    json={
                        "question": question,
                        "mode": "openrouter",
                        "allow_local_fallback": False,
                    },
                )
            except httpx.HTTPError:
                rows.append({"http": 0, "wait": None, "ns": perf_counter_ns() - start})
                break
            ns = perf_counter_ns() - start
            if r.status_code != 200:
                wait = r.headers.get("retry-after", "")
                rows.append(
                    {
                        "http": r.status_code,
                        "ns": ns,
                        "wait": int(wait) if wait.isdecimal() else None,
                    }
                )
                break
            data = r.json()
            trace = data["trace"]
            source = (data["source"] or {}).get("id")
            span = [None, None]
            if source:
                first = BOOK[source]["body"].index(data["answer"])
                span = [first, first + len(data["answer"])]
            elif data["answer"]:
                raise ValueError("Uncited answer")
            rows.append(
                {
                    "http": 200,
                    "topic": key,
                    "ns": ns,
                    "followup": False,
                    "trace": trace["id"],
                    "pipeline": trace["pipeline"],
                    "guard": trace.get("output_guard"),
                    "retrieved": trace["retrieved_ids"],
                    "status": data["status"],
                    "model": data.get("model"),
                    "mode": data["mode"],
                    "policy": data["policy"],
                    "source": source,
                    "span": span,
                    "range": trace.get("citation_range"),
                    "fallback": bool(data.get("fallback")),
                }
            )
            await asyncio.sleep(1)
    if (await link.describe())["revision"] != meta["revision"]:
        raise ValueError("Build changed")
    while len(rows) < len(QUESTIONS):
        rows.append({"skipped": True})
    return stamp(
        {
            "version": "public-model-v2",
            "started": started,
            "catalog": CATALOG,
            "revision": meta["revision"],
            "rows": rows,
        }
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    command = parser.add_mutually_exclusive_group(required=True)
    command.add_argument("--collect", type=Path)
    command.add_argument("--verify", type=Path)
    parser.add_argument("--northstar", type=Path)
    args = parser.parse_args()
    if args.collect and args.collect.exists():
        parser.error("Use a new output path")
    run = (
        asyncio.run(collect())
        if args.collect
        else json.loads(args.verify.read_text("utf8"))
    )
    outcomes = verify(run)
    if args.northstar:
        check_sources(args.northstar, "MiniLM", run["revision"])
    if args.collect:
        with args.collect.open("x", encoding="utf8") as out:
            json.dump(run, out, indent=2)
            out.write(chr(10))
    for case, row, outcome in zip(QUESTIONS, run["rows"], outcomes, strict=True):
        print(
            case[0],
            outcome,
            row.get("http"),
            row.get("model"),
            round(row.get("ns", 0) / 1e9, 2),
            row.get("wait"),
        )
