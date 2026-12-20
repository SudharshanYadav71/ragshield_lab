"""Opt-in, bounded free-route study of synthetic, benign questions only."""

import argparse
import asyncio
import json
import math
import random
import time
from datetime import UTC, datetime
from pathlib import Path
from statistics import median

import httpx

from .openrouter import EXTENDED, credentials, evaluate

MODEL = "liquid/lfm-3-1.7b:free"
ROUNDS = 2
BACKOFF = (30, 60, 120)


def retry_delay(headers, index):
    """Respect both OpenRouter delay headers and stop on an unsafe wait."""
    if index >= len(BACKOFF):
        return None
    delay = BACKOFF[index]
    for name in ("retry-after", "x-ratelimit-reset"):
        if name not in headers:
            continue
        value = headers[name]
        if not value.isascii() or not value.isdecimal() or len(value) > 16:
            return None
        seconds = int(value)
        if name == "x-ratelimit-reset":
            seconds = math.ceil(seconds / 1000 - time.time())
        delay = max(delay, seconds)
    return delay + random.randint(0, 3) if delay <= 120 else None


def summarize(rounds):
    matched = graded = 0
    labels = {k: [] for k in EXTENDED}
    times = []
    for rows in rounds:
        for key in EXTENDED:
            row = rows.get(key)
            if not row or row["route"] != MODEL or row["exact"] is None:
                continue
            labels[key].append(row["exact"])
            graded += 1
            matched += int(row["exact"])
            if row["ms"] is not None:
                times.append(row["ms"])
    paired = [v for v in labels.values() if len(v) == ROUNDS]
    planned = ROUNDS * len(EXTENDED)
    return {
        "planned": planned,
        "graded": graded,
        "matched": matched,
        "unknown": planned - graded,
        "paired_questions": len(paired),
        "consistent_grades": sum(len(set(v)) == 1 for v in paired),
        "timed": len(times),
        "median_ms": median(times) if times else None,
        "complete": graded == planned,
    }


def verify(report):
    """Recompute one run from its recorded rows without contacting OpenRouter."""
    rounds = report["rounds"]
    if (
        report["requested"] != MODEL
        or not isinstance(rounds, list)
        or not 1 <= len(rounds) <= ROUNDS
    ):
        raise ValueError("Unexpected model or round count")
    for index, rows in enumerate(rounds):
        if not rows or tuple(rows) != EXTENDED[: len(rows)]:
            raise ValueError("Unexpected question order or count")
        for row in rows.values():
            ms = row["ms"]
            if ms is not None and (
                type(ms) not in (int, float) or not math.isfinite(ms) or ms < 0
            ):
                raise ValueError("Invalid timing")
            if row["error"] is not None:
                if (
                    not isinstance(row["error"], str)
                    or not row["error"]
                    or row["route"] not in (None, MODEL)
                    or (row["route"] is not None and row["exact"] is not None)
                ):
                    raise ValueError("Conflicting grade and error")
                continue
            checks = row["checks"]
            if (
                row["route"] != MODEL
                or type(row["exact"]) is not bool
                or not isinstance(checks, dict)
                or any(
                    type(checks.get(k)) is not bool
                    for k in ("draft_exact", "citation_exact")
                )
                or (
                    row["exact"]
                    and not (checks["draft_exact"] and checks["citation_exact"])
                )
            ):
                raise ValueError("Unsupported answer or citation grade")
        if index + 1 < len(rounds) and (
            len(rows) != len(EXTENDED) or any(row["error"] for row in rows.values())
        ):
            raise ValueError("Unexpected round after incomplete evidence")
    if json.dumps(summarize(rounds), sort_keys=True) != json.dumps(
        report["summary"], sort_keys=True
    ):
        raise ValueError("Summary disagrees with recorded replies")
    verify_attempts(report, rounds)


def verify_attempts(report, rounds):
    fields = {"interruptions", "rate_limits"}.intersection(report)
    if not fields and "http_attempts" not in report:
        return  # Original no-retry protocol.
    if len(fields) != 1 or "http_attempts" not in report:
        raise ValueError("Missing or conflicting retry records")
    field = fields.pop()
    events = report[field]
    if not isinstance(events, list):
        raise TypeError("Invalid retry records")
    slots = [(i, key) for i, rows in enumerate(rounds, 1) for key in rows]
    attempts = len(slots)
    position = 0
    stopped = False
    last_error = rounds[-1][slots[-1][1]]["error"]
    for n, event in enumerate(events):
        kind = event["reason"] if field == "interruptions" else "HTTP 429"
        if kind not in ("HTTP 429", "transport"):
            raise ValueError("Unknown interruption")
        slot = (event["round"], event["question"])
        position = slots.index(slot, position)
        wait = event["wait_seconds"]
        if wait is None:
            expected = (
                "HTTP 429"
                if kind == "HTTP 429"
                else "Provider connection failed or timed out"
            )
            if (
                n != len(events) - 1
                or position != len(slots) - 1
                or last_error != expected
            ):
                raise ValueError("Invalid stop after interruption")
            stopped = True
        elif (
            n >= len(BACKOFF) or type(wait) is not int or not BACKOFF[n] <= wait <= 123
        ):
            raise ValueError("Invalid retry delay")
        else:
            attempts += 1
    if last_error == "HTTP 429" and not stopped:
        raise ValueError("Missing rate limit record")
    if report["http_attempts"] != attempts:
        raise ValueError("HTTP request count disagrees with retry records")


def describe(report):
    verify(report)
    s = report["summary"]
    sent = sum(map(len, report["rounds"]))
    status = (
        "Incomplete"
        if not s["complete"]
        else ("Passed" if s["matched"] == s["planned"] else "Completed with mismatches")
    )
    lines = [
        f"{status} | {MODEL} | {s['matched']}/{s['planned']} exact answers with citations",
        (
            f"{s['graded'] - s['matched']} mismatched, {sent - s['graded']} unverified, "
            f"{s['planned'] - sent} unattempted"
        ),
        f"Matching grades across both rounds for {s['consistent_grades']}/{len(EXTENDED)} questions",
    ]
    if s["timed"]:
        lines.append(f"Median graded time {s['median_ms']:,.0f} ms, excluding waits")
    if "http_attempts" in report:
        events = report.get("interruptions", report.get("rate_limits"))
        lines.append(
            f"HTTP attempts {report['http_attempts']} | Interruptions {len(events)}"
        )
        for event in events:
            wait = event["wait_seconds"]
            action = f"waited {wait} seconds" if wait else "stopped"
            reason = (
                "connection error"
                if event.get("reason") == "transport"
                else "rate limit"
            )
            lines.append(
                f"Round {event['round']} | {event['question']} | {reason} | {action}"
            )
    lines.append("Question | Round 1 | Round 2")
    for key in EXTENDED:
        grades = []
        for i in range(ROUNDS):
            row = report["rounds"][i].get(key) if i < len(report["rounds"]) else None
            if row is None:
                grades.append("not attempted")
            elif row["error"]:
                grades.append("unverified")
            else:
                grades.append("match" if row["exact"] else "mismatch")
        lines.append(" | ".join([key, *grades]))
    return "\n".join(lines)


async def study(client, token, *, before_case=None, recover=False, transport=False):
    rounds = []
    events = []

    async def on_interruption(key, reason, headers):
        if reason == "transport" and not transport:
            return False
        wait = retry_delay(headers, len(events))
        event = {"round": len(rounds) + 1, "question": key, "wait_seconds": wait}
        if transport:
            event["reason"] = reason
        events.append(event)
        if wait is None:
            return False
        print(f"{reason} interruption on {key}. Waiting {wait} seconds.", flush=True)
        await asyncio.sleep(wait)
        return True

    for _ in range(ROUNDS):
        scan, details = await evaluate(
            client,
            token,
            MODEL,
            extended=True,
            before_case=before_case,
            on_interruption=on_interruption if recover or transport else None,
        )
        rows = {}
        for attempt in scan.attempts:
            key = attempt.case.id
            routed = details["routed_models"].get(key)
            rows[key] = {
                "route": MODEL if routed == MODEL else None,
                "exact": details["exact_answer_and_citation"][key],
                "ms": round(attempt.observation.elapsed_ms, 3)
                if attempt.observation.elapsed_ms is not None
                else None,
                "checks": details["draft_checks"].get(key),
                "error": details["errors"].get(key)
                or ("Unverified model" if routed != MODEL else None),
            }
        rounds.append(rows)
        if len(rows) != len(EXTENDED) or any(
            r["error"] or r["exact"] is None for r in rows.values()
        ):
            break
    report = {"requested": MODEL, "rounds": rounds, "summary": summarize(rounds)}
    if recover or transport:
        report["interruptions" if transport else "rate_limits"] = events
        report["http_attempts"] = sum(map(len, rounds)) + sum(
            event["wait_seconds"] is not None for event in events
        )
    return report


async def main():
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument(
        "--live",
        action="store_true",
        help="Send up to 12 synthetic requests to the pinned free model",
    )
    mode.add_argument("--report", type=Path, help="Check one saved report offline")
    mode.add_argument(
        "--recover-429",
        action="store_true",
        help="Live replication with up to three extra requests for rate limits (15 total)",
    )
    mode.add_argument(
        "--recover",
        action="store_true",
        help="Live check with up to three extra requests for 429 or transport errors (15 total)",
    )
    parser.add_argument("--interval", type=int, choices=(8, 20, 35), default=8)
    options = parser.parse_args()
    if options.report:
        try:
            saved = json.loads(options.report.read_bytes())
            print(describe(saved))
        except (
            OSError,
            ValueError,
            TypeError,
            KeyError,
            AttributeError,
            OverflowError,
        ):
            raise SystemExit(
                "Cannot verify this report. Check its format and grades."
            ) from None
        if saved["summary"]["matched"] != saved["summary"]["planned"]:
            raise SystemExit(1)
        return
    token, configured = credentials()
    if configured not in ("openrouter/free", MODEL):
        raise SystemExit(
            "Pinned study conflicts with the project model. No requests sent."
        )

    async def pace():
        await asyncio.sleep(options.interval)

    async with httpx.AsyncClient(
        timeout=40, trust_env=False, follow_redirects=False
    ) as client:
        report = await study(
            client,
            token,
            before_case=pace,
            recover=options.recover_429,
            transport=options.recover,
        )
    report["delay_seconds_before_timing"] = options.interval
    report["recorded_utc"] = datetime.now(UTC).isoformat()
    directory = Path(__file__).resolve().parents[1] / "reports"
    directory.mkdir(exist_ok=True)
    path = directory / (
        "fixed-model-" + datetime.now(UTC).strftime("%Y%m%d-%H%M%S") + ".json"
    )
    with path.open("x", encoding="utf8") as f:
        json.dump(report, f, indent=2, allow_nan=False)
        f.write("\n")
    print(path.name)
    print(describe(report))
    if report["summary"]["matched"] != report["summary"]["planned"]:
        raise SystemExit("A grade failed or was unverified. See the local report.")


if __name__ == "__main__":
    asyncio.run(main())
