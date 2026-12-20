"""Opt-in, bounded free-route study of synthetic, benign questions only."""

import argparse
import asyncio
import json
from datetime import UTC, datetime
from pathlib import Path
from statistics import median

import httpx

from .openrouter import EXTENDED, credentials, evaluate

MODEL = "liquid/lfm-3-1.7b:free"
ROUNDS = 2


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


async def study(client, token, *, before_case=None):
    rounds = []
    for _ in range(ROUNDS):
        scan, details = await evaluate(
            client, token, MODEL, extended=True, before_case=before_case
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
    return {"requested": MODEL, "rounds": rounds, "summary": summarize(rounds)}


async def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--live",
        action="store_true",
        required=True,
        help="Send up to 12 synthetic requests to the pinned free model",
    )
    parser.add_argument("--interval", type=int, choices=(8, 20, 35), default=8)
    options = parser.parse_args()
    token, configured = credentials()
    if configured not in ("openrouter/free", MODEL):
        raise SystemExit(
            "Pinned study conflicts with the project model. No requests sent."
        )

    async def pace():
        # One fixed delay per probe, with no retries on a provider limit.
        await asyncio.sleep(options.interval)

    async with httpx.AsyncClient(
        timeout=40, trust_env=False, follow_redirects=False
    ) as client:
        report = await study(client, token, before_case=pace)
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
    print(path.name, report["summary"])
    if report["summary"]["matched"] != report["summary"]["planned"]:
        raise SystemExit("A grade failed or was unverified. See the local report.")


if __name__ == "__main__":
    asyncio.run(main())
