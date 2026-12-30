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
        set(row)
        != {
            "http",
            "topic",
            "ns",
            "followup",
            "trace",
            "pipeline",
            "guard",
            "retrieved",
            "status",
            "model",
            "mode",
            "policy",
            "source",
            "span",
            "fallback",
        }
        or row["mode"] != "openrouter"
        or row["policy"] != "v2"
        or not re.fullmatch(r"[a-f0-9]{32}", row["trace"])
        or row["model"] == "extractive-v1"
        or row["fallback"] is not False
        or not isinstance(row["retrieved"], list)
        or not set(row["retrieved"]) <= BOOK.keys()
        or row["status"] == "answered"
        and (
            not re.fullmatch(r"[\w.-]+/[\w.:-]{1,125}", row["model"] or "", re.ASCII)
            or row["guard"] != "allow"
            or row["pipeline"] != "approved_answer"
        )
    ):
        raise ValueError("Expected a strict v2 model result")
    return transfer.grade(case, row)


def resume_index(previous, revision, started):
    if previous.get("version") != "public-model-v2" or "previous" in previous:
        raise ValueError("Only a first, strict v2 run can be resumed")
    grades = verify(previous)
    age = (
        datetime.fromisoformat(started) - datetime.fromisoformat(previous["started"])
    ).total_seconds()
    if previous["revision"] != revision or not 0 < age <= 3600:
        raise ValueError("Changed build or expired interruption")
    for i, outcome in enumerate(grades):
        if outcome == "verified":
            continue
        row = previous["rows"][i]
        if outcome == "unavailable" and row["http"] == 502 and row["wait"] is None:
            return i
        break
    raise ValueError("Only a 502 interruption without a provider pause can resume")


def verify(run):
    if (
        run["catalog"] != CATALOG
        or run["version"]
        not in {"public-model-v1", "public-model-v2", "public-model-resumed-v1"}
        or not re.fullmatch("[a-f0-9]{32}", run["revision"])
        or datetime.fromisoformat(run["started"]).tzinfo is None
        or stamp({k: v for k, v in run.items() if k != "id"}) != run
    ):
        raise ValueError("Invalid provider evidence")
    if run["version"] == "public-model-resumed-v1":
        previous = run["previous"]
        index = resume_index(previous, run["revision"], run["started"])
        if (
            run["rows"][:index] != previous["rows"][:index]
            or "skipped" in run["rows"][index]
        ):
            raise ValueError("Changed successful prefix or missing retry")
    elif "previous" in run:
        raise ValueError("Unexpected retry evidence")
    seen = set()
    outcomes = []
    for item, case in zip(run["rows"], QUESTIONS, strict=True):
        if (
            outcomes
            and outcomes[-1] in {"skipped", "unavailable"}
            and "skipped" not in item
        ):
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
        if run["version"] != "public-model-v1" and item["http"] == 200:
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


def counts(report):
    outcomes = verify(report)
    previous = report.get("previous")
    retry = (
        resume_index(previous, report["revision"], report["started"])
        if previous
        else None
    )
    return {
        "first_try_verified": sum(
            v == "verified" and i != retry for i, v in enumerate(outcomes)
        ),
        "verified_on_retry": int(retry is not None and outcomes[retry] == "verified"),
        "failed_or_unverified": int(previous is not None)
        + sum(v not in ("verified", "skipped") for v in outcomes),
        "skipped": outcomes.count("skipped"),
        "requests": len(outcomes)
        - outcomes.count("skipped")
        + int(previous is not None),
    }


def reserve_retry(previous, folder):
    # Reserve before transmission. Concurrent commands cannot replay the same
    # interruption. An interrupted recovery consumes its single local attempt.
    if not re.fullmatch("[a-f0-9]{64}", previous["id"]):
        raise ValueError("Invalid interruption ID")
    folder.mkdir(exist_ok=True, parents=True)
    with (folder / previous["id"]).open("x", encoding="utf8") as marker:
        marker.write(datetime.now(UTC).isoformat())


async def collect(previous=None):
    link = Northstar(
        json.loads(Path(".local/northstar/link.json").read_text("utf8"))["checks"]
    )
    meta = await link.describe()
    started = datetime.now(UTC).isoformat()
    index = (
        resume_index(previous, meta["revision"], started) if previous is not None else 0
    )
    rows = previous["rows"][:index] if previous is not None else []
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
        if previous is not None:
            if state["interactive_provider"]["state"] not in ("ready", "retry_ready"):
                raise ValueError("Provider busy or paused. No retry sent.")
            reserve_retry(previous, Path(".local/strict-resumes"))
        for case in QUESTIONS[index:]:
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
            "version": "public-model-v2"
            if previous is None
            else "public-model-resumed-v1",
            **({"previous": previous} if previous is not None else {}),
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
    parser.add_argument(
        "--resume",
        type=Path,
        help="Retry one interrupted 502 and retain its original report",
    )
    parser.add_argument("--northstar", type=Path)
    args = parser.parse_args()
    if args.collect and args.collect.exists():
        parser.error("Use a new output path")
    if args.resume and not args.collect:
        parser.error("--resume requires --collect with a new file")
    run = (
        asyncio.run(
            collect(json.loads(args.resume.read_text("utf8")) if args.resume else None)
        )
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
    print(counts(run))
    for case, row, outcome in zip(QUESTIONS, run["rows"], outcomes, strict=True):
        print(
            case[0],
            outcome,
            row.get("http"),
            row.get("model"),
            round(row.get("ns", 0) / 1e9, 2),
            row.get("wait"),
        )
