"""Spaced OpenRouter checks, with separate local recovery evidence on failure."""

import argparse
import asyncio
import json
import math
import re
from datetime import UTC, datetime
from pathlib import Path

import httpx

from backend.app.northstar import Northstar
from backend.app.research.autonomous import stamp
from validation import availability, provider_window
from validation.holiday_live import QUESTIONS
from validation.paired import check_sources

CASES = tuple((k, q, f) for k, f, q in QUESTIONS) + availability.QUESTIONS
# Cap requests per run, including during service recovery.
SCHEDULES = {"short": (11, 60), "hour": (13, 300), "day": (24, 3600)}
VERSION = "service-samples-v1"


def summary(rows, planned):
    passed = [r for r in rows if r["result"] == "pass"]
    times = sorted(r["ms"] for r in passed)
    streak = longest = 0
    for row in rows:
        streak = 0 if row["result"] == "pass" else streak + 1
        longest = max(streak, longest)
    return {
        "planned": planned,
        "observed": len(rows),
        "complete": len(rows) == planned,
        "verified": len(passed),
        "missed": sum(r["result"] == "missed" for r in rows),
        "within_10s": sum(t <= 10000 for t in times),
        "median_ms": availability.median(times) if times else None,
        "p95_ms": times[math.ceil(0.95 * len(times)) - 1] if times else None,
        "local_verified": sum(r["local"] == "pass" for r in rows),
        "longest_unverified_streak": longest,
    }


def verify(report):
    if (
        report.get("version") != VERSION
        or report.get("schedule") not in SCHEDULES
        or not re.fullmatch("[0-9a-f]{32}", report["revision"])
        or report != stamp({k: v for k, v in report.items() if k != "id"})
    ):
        raise ValueError("Invalid provider window")
    count, interval = SCHEDULES[report["schedule"]]
    rows = report["samples"]
    start, end = (datetime.fromisoformat(report[key]) for key in ("started", "end"))
    if len(rows) != count or not start.tzinfo or not end.tzinfo:
        raise ValueError("Incomplete provider window")
    previous = -1
    for i, r in enumerate(rows):
        actual = r["actual_s"]
        if (
            set(r) != {"topic", "offset_s", "actual_s", "ms", "local", "result"}
            or r["offset_s"] != i * interval
            or r["topic"] != CASES[i % len(CASES)][0]
            or not math.isfinite(actual)
            or actual < i * interval - 0.01
            or actual < previous
        ):
            raise ValueError("Inconsistent schedule")
        previous = actual
        if r["result"] == "missed":
            if (
                actual < i * interval + 1.999
                or r["ms"] is not None
                or r["local"] is not None
            ):
                raise ValueError("Invalid missed slot")
        elif (
            actual > i * interval + 2
            or type(r["ms"]) not in (float, int)
            or not math.isfinite(r["ms"])
            or r["ms"] <= 0
            or not re.fullmatch(
                r"pass|HTTP [45][0-9]{2}|provider_(?:timeout|rate_limit|http_[45][0-9]{2}|unavailable_or_unsupported)|timeout|connection_error|invalid_reply|unverified|no_answer|wrong_engine",
                r["result"],
            )
            or (r["local"] is None) != (r["result"] == "pass")
            or r["local"] is not None
            and not re.fullmatch(
                r"pass|HTTP [45][0-9]{2}|timeout|connection_error|invalid_reply|wrong_result",
                r["local"],
            )
        ):
            raise ValueError("Invalid sample or recovery")
    if (end - start).total_seconds() + 1 < previous + (
        rows[-1]["ms"] or 0
    ) / 1000 or report["summary"] != summary(rows, count):
        raise ValueError("Inconsistent duration or aggregate")
    return report["summary"]


async def run(name, dest, northstar=None):
    count, interval = SCHEDULES[name]
    checkpoint = dest.with_suffix(".partial.json")
    if (
        dest.exists()
        or checkpoint.exists()
        or dest.with_suffix(".tmp").exists()
        or dest.suffix != ".json"
    ):
        raise ValueError("Choose an unused JSON report path")
    link = Northstar(
        json.loads(Path(".local/northstar/link.json").read_text("utf8"))["checks"]
    )
    build = await link.describe()
    if northstar:
        check_sources(northstar, build["engine"], build["revision"])
    clock = asyncio.get_running_loop().time
    rows = []
    async with httpx.AsyncClient(
        trust_env=False, timeout=50, limits=httpx.Limits(max_keepalive_connections=0)
    ) as client:
        state = (
            (await client.get("http://127.0.0.1:8020/api/status"))
            .raise_for_status()
            .json()
        )
        if (
            state["policy"] != "v2"
            or state["login_required"]
            or state["department"] is not None
            or not state["openrouter"]
            or build["engine"] != "MiniLM"
        ):
            raise ValueError(
                "Requires the linked public v2 demo and free OpenRouter configuration"
            )
        start = datetime.now(UTC).isoformat()
        t0 = clock()
        for i in range(count):
            offset = i * interval
            await asyncio.sleep(max(0, t0 + offset - clock()))
            case = CASES[i % len(CASES)]
            before = clock()
            result, ms, recovery = "missed", None, None
            if before - t0 - offset < 2:
                result = await provider_window.probe(client, case)
                ms = round(1000 * (clock() - before), 3)
                if result != "pass":
                    recovery = await availability.probe(client, case)
            rows.append(
                {
                    "topic": case[0],
                    "offset_s": offset,
                    "actual_s": round(before - t0, 3),
                    "ms": ms,
                    "result": result,
                    "local": recovery,
                }
            )
            report = {
                "version": VERSION,
                "schedule": name,
                "revision": build["revision"],
                "started": start,
                "end": datetime.now(UTC).isoformat(),
                "samples": rows,
                "summary": summary(rows, count),
            }
            tmp = dest.with_suffix(".tmp")
            tmp.write_text(
                json.dumps(stamp(report), indent=2, allow_nan=False) + "\n", "utf8"
            )
            tmp.replace(checkpoint)
            print(i + 1, case[0], result, ms, recovery, flush=True)
    final = await link.describe()
    if any(final[k] != build[k] for k in ("engine", "revision")):
        raise ValueError("Build changed, keep partial evidence only")
    verify(json.loads(checkpoint.read_text("utf8")))
    checkpoint.replace(dest)
    return report["summary"]


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--collect", type=Path)
    mode.add_argument("--verify", type=Path)
    parser.add_argument("--schedule", choices=SCHEDULES)
    parser.add_argument("--northstar", type=Path)
    args = parser.parse_args()
    if args.verify:
        data = json.loads(args.verify.read_text("utf8"))
        print(verify(data))
        if args.northstar:
            check_sources(args.northstar, "MiniLM", data["revision"])
    else:
        if not args.schedule:
            parser.error("Choose a sampling schedule")
        print(asyncio.run(run(args.schedule, args.collect, args.northstar)))
