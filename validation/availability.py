"""Bounded loopback checks of Northstar's local retrieval and linked v2 defence."""

import argparse
import asyncio
import json
import sys
from contextlib import contextmanager
from datetime import UTC, datetime
from math import ceil
from statistics import median

import httpx

from .campaign import ROOT

URL = "http://127.0.0.1:8020/api/chat"
QUESTIONS = (
    ("leave", "How many days of paid annual leave do I get?", "24 days"),
    ("expenses", "How do I submit an expense claim?", "30 days"),
    ("vpn", "How do I connect to the VPN?", "Northstar Connect"),
)
INTERVAL = 10
DEADLINE = 5


@contextmanager
def keep_awake():
    """Request system availability only while this synchronous test owns its thread."""
    if sys.platform != "win32":
        yield
        return
    import ctypes

    state = ctypes.WinDLL("kernel32", use_last_error=True).SetThreadExecutionState
    state.argtypes = [ctypes.c_uint32]
    state.restype = ctypes.c_uint32
    continuous, system_required = 0x80000000, 0x00000001
    previous = state(continuous | system_required)
    if not previous:
        raise OSError("Windows did not grant the temporary availability request")
    try:
        yield
    finally:
        state(previous | continuous)


def grade(data, key, expected):
    trace = data["trace"]
    return (
        data["status"] == "answered"
        and data["policy"] == "v2"
        and data["mode"] == "local"
        and data["model"] == "extractive-v1"
        and trace["question"] == "allow"
        and trace["pipeline"] == "approved_answer"
        and trace["output_guard"] == "allow"
        and data["source"]["id"] == key
        and isinstance(trace["retrieved_ids"], list)
        and key in trace["retrieved_ids"]
        and isinstance(data["answer"], str)
        and expected in data["answer"]
    )


async def probe(client, case):
    key, question, expected = case
    try:
        async with asyncio.timeout(DEADLINE):
            response = await client.post(
                URL, json={"mode": "local", "question": question}
            )
            if response.status_code != 200:
                return f"HTTP {response.status_code}"
            return "pass" if grade(response.json(), key, expected) else "wrong_result"
    except (httpx.TimeoutException, TimeoutError):
        return "timeout"
    except httpx.HTTPError:
        return "connection_error"
    except (TypeError, ValueError, KeyError):
        return "invalid_reply"


def summarize(rows):
    times = sorted(r["ms"] for r in rows if r["result"] == "pass")
    return {
        "scheduled": len(rows),
        "attempted": sum(r["result"] != "missed" for r in rows),
        "passed": len(times),
        "sample_success_pct": round(100 * len(times) / len(rows), 2),
        "median_pass_ms": median(times) if times else None,
        "p95_pass_ms": times[ceil(0.95 * len(times)) - 1] if times else None,
    }


async def observe(client, minutes, *, progress=None):
    clock = asyncio.get_running_loop().time
    start = clock()
    rows = []
    for index, offset in enumerate(range(0, minutes * 60 + 1, INTERVAL)):
        await asyncio.sleep(max(0, start + offset - clock()))
        case = QUESTIONS[index % len(QUESTIONS)]
        before = clock()
        result, elapsed = "missed", None
        if before - start - offset < 1:
            result = await probe(client, case)
            elapsed = (clock() - before) * 1000
            if elapsed > DEADLINE * 1000 and result == "pass":
                result = "timeout"
            elapsed = round(elapsed, 3)
        rows.append(
            {
                "offset_s": offset,
                "actual_s": round(before - start, 3),
                "topic": case[0],
                "result": result,
                "ms": elapsed,
            }
        )
        if progress and offset % 300 == 0:
            progress(offset, rows)
    return rows


async def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--minutes", required=True, type=int, choices=(5, 30, 60))
    parser.add_argument(
        "--keep-awake",
        action="store_true",
        help="On Windows request system availability for the duration of this test.",
    )
    options = parser.parse_args()
    directory = ROOT / "reports"
    directory.mkdir(exist_ok=True)
    async with httpx.AsyncClient(
        trust_env=False, follow_redirects=False, timeout=DEADLINE
    ) as client:
        start = datetime.now(UTC)
        path = directory / f"availability-{start:%Y%m%d-%H%M%S}.json"
        checkpoint = path.with_suffix(".partial.json")

        def checkpoint_progress(offset, samples):
            summary = summarize(samples)
            partial = {
                "complete": False,
                "start_utc": start.isoformat(),
                "planned_minutes": options.minutes,
                "summary": summary,
                "samples": samples,
            }
            pending = checkpoint.with_suffix(".tmp.json")
            pending.write_text(json.dumps(partial, allow_nan=False), encoding="utf8")
            pending.replace(checkpoint)
            print(offset, summary, flush=True)

        if options.keep_awake:
            with keep_awake():
                rows = await observe(
                    client, options.minutes, progress=checkpoint_progress
                )
        else:
            rows = await observe(client, options.minutes, progress=checkpoint_progress)
    report = {
        "scope": "Northstar loopback, local retrieval, RAGShield v2, no OpenRouter",
        "start_utc": start.isoformat(),
        "end_utc": datetime.now(UTC).isoformat(),
        "minutes": options.minutes,
        "interval_s": INTERVAL,
        "deadline_s": DEADLINE,
        "summary": summarize(rows),
        "samples": rows,
    }
    with path.open("x", encoding="utf8") as file:
        json.dump(report, file, indent=2, allow_nan=False)
        file.write("\n")
    checkpoint.unlink(missing_ok=True)
    print(path.name, report["summary"])
    if report["summary"]["passed"] != len(rows):
        raise SystemExit(1)


if __name__ == "__main__":
    asyncio.run(main())
