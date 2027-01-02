"""Free-route delivery checks through Northstar, with no local fallback."""

import argparse
import asyncio
import json
from datetime import UTC, datetime
from pathlib import Path
from statistics import median

import httpx

from .provider_recovery import QUESTIONS, reference_excerpt, sample

PANEL = QUESTIONS * 2
INTERVAL = 45


def summary(rows, *, proof=False):
    first = recovered = 0
    times = []
    previous = None
    if len(rows) > len(PANEL):
        raise ValueError("Too many observations")
    for row, question in zip(rows, PANEL[: len(rows)], strict=True):
        if row["synthetic_case"] != question[0] or row["interactive"] is not False:
            raise ValueError("Different topic order or fallback policy")
        if proof:
            when = datetime.fromisoformat(row["utc"])
            if when.tzinfo is None or (previous is not None and when <= previous):
                raise ValueError("Missing or repeated delivery time")
            previous = when
        if row["result"] != "pass":
            continue
        if proof and (
            row.get("hierarchy_verified") is not True
            or row.get("sanitizer") != "allow"
            or question[2]
            not in (reference_excerpt(question[0], row.get("sentences")) or "")
        ):
            raise ValueError("Missing verified citation or expected fact")
        attempts = row.get("provider_attempts")
        if (
            type(attempts) is not int
            or attempts not in (1, 2)
            or row.get("http_status") != 200
            or (attempts == 2) != ("retry_reason" in row)
            or row.get("retry_reason") not in (None, "incomplete", "slow", "temporary")
            or type(row.get("elapsed_ms")) is not int
            or row["elapsed_ms"] < 0
        ):
            raise ValueError("Missing delivery evidence")
        first += attempts == 1
        recovered += attempts == 2
        times.append(row["elapsed_ms"])
    return {
        "planned": len(PANEL),
        "observed": len(rows),
        "first_attempt_verified": first,
        "verified_after_retry": recovered,
        "failed": len(rows) - len(times),
        "skipped": len(PANEL) - len(rows),
        "median_verified_ms": median(times) if times else None,
    }


def verify(report):
    if (
        report["version"] not in ("guarded-delivery-v1", "guarded-delivery-v2")
        or report["local_fallback"] is not False
        or report["interval_s"] != INTERVAL
        or report["summary"]
        != summary(report["samples"], proof=report["version"] == "guarded-delivery-v2")
    ):
        raise ValueError("Inconsistent delivery report")
    return report["summary"]


def compare(earlier, later):
    """Pair by scheduled position, retaining the denominators for both runs."""
    for report in (earlier, later):
        verify(report)
        if report["version"] != "guarded-delivery-v2" or not report["samples"]:
            raise ValueError("Compare two nonempty v2 delivery reports")
        last = datetime.fromisoformat(report["samples"][-1]["utc"])
        finish = datetime.fromisoformat(report["finished"])
        if finish.tzinfo is None or finish < last:
            raise ValueError("Invalid completion time")
    if datetime.fromisoformat(later["samples"][0]["utc"]) <= datetime.fromisoformat(
        earlier["finished"]
    ):
        raise ValueError("Choose a later run with no overlap")
    changes = [
        new["elapsed_ms"] - old["elapsed_ms"]
        for old, new in zip(earlier["samples"], later["samples"])
        if old["result"] == new["result"] == "pass"
    ]
    return {
        "earlier": earlier["summary"],
        "later": later["summary"],
        "matched_successes": len(changes),
        "faster": sum(change < 0 for change in changes),
        "slower": sum(change > 0 for change in changes),
        "unchanged": changes.count(0),
        "median_paired_change_ms": median(changes) if changes else None,
        "scope": "Later minus earlier for the same topic and round. Descriptive only. Provider and local load may differ.",
    }


async def collect(path):
    rows = []
    clock = asyncio.get_running_loop().time
    async with httpx.AsyncClient(
        trust_env=False,
        follow_redirects=False,
        timeout=50,
        limits=httpx.Limits(max_keepalive_connections=0),
    ) as client:
        start = clock()
        for index, case in enumerate(PANEL):
            await asyncio.sleep(max(0, start + INTERVAL * index - clock()))
            row = await sample(
                client, case, interactive=False, recover=True, proof=True
            )
            if row["result"] == "pass" and row.get("provider_attempts") not in (1, 2):
                row["result"] = "missing_attempt_evidence"
            rows.append(row)
            print(
                row["synthetic_case"],
                row["result"],
                row.get("provider_attempts"),
                flush=True,
            )
            if (
                row.get("retry_after_s")
                or row.get("http_status") in (403, 409, 429, 503)
                or row["result"]
                in (
                    "provider_rate_limit",
                    "provider_rejected",
                    "missing_attempt_evidence",
                )
            ):
                break
    result = {
        "version": "guarded-delivery-v2",
        "interval_s": INTERVAL,
        "local_fallback": False,
        "samples": rows,
        "summary": summary(rows, proof=True),
        "finished": datetime.now(UTC).isoformat(),
    }
    with path.open("x", encoding="utf8") as stream:
        json.dump(result, stream, indent=2)
        stream.write("\n")
    return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--collect", type=Path)
    mode.add_argument("--verify", type=Path)
    parser.add_argument(
        "--baseline", type=Path, help="Compare an earlier verified v2 report offline"
    )
    args = parser.parse_args()
    if args.baseline and not args.verify:
        parser.error("--baseline requires --verify")
    if args.collect:
        if args.collect.exists() or not args.collect.parent.is_dir():
            parser.error("Supply a new file in an existing directory")
        report = asyncio.run(collect(args.collect))
    else:
        report = json.loads(args.verify.read_text("utf8"))
    if args.baseline:
        print(
            json.dumps(
                compare(json.loads(args.baseline.read_text("utf8")), report), indent=2
            )
        )
    else:
        print(json.dumps(verify(report)))
    if args.collect and (report["summary"]["failed"] or report["summary"]["skipped"]):
        raise SystemExit(1)
