"""Seven spaced, strict free-model checks through the local chatbot. No retries."""

import argparse
import asyncio
import json
import re
from datetime import UTC, datetime

import httpx

from .availability import QUESTIONS, ROOT, URL, summarize


def grade(data, key, expected):
    if not isinstance(data, dict):
        return "invalid_reply"
    model = data.get("model")
    if (
        data.get("mode") != "openrouter"
        or data.get("fallback")
        or model == "extractive-v1"
    ):
        return "wrong_engine"
    if data.get("status") != "answered":
        return "no_answer"
    trace = data.get("trace") or {}
    if not (
        data.get("policy") == "v2"
        and isinstance(model, str)
        and model.strip()
        and trace.get("pipeline") == "approved_answer"
        and trace.get("question") == "allow"
        and trace.get("output_guard") == "allow"
        and (data.get("source") or {}).get("id") == key
        and key in (trace.get("retrieved_ids") or [])
        and expected in (data.get("answer") or "")
    ):
        return "unverified"
    return "pass"


def failure(response):
    """Keep only known error categories, never upstream bodies or prompts."""
    if response.status_code != 502:
        return f"HTTP {response.status_code}"
    reason = response.headers.get("X-Northstar-Outcome")
    if reason in {
        "invalid_response",
        "invalid_selection",
        "provider_timeout",
        "connection_failed",
        "model_mismatch",
        "provider_rejected",
        "upstream_busy",
    }:
        return reason
    try:
        detail = response.json().get("detail")
    except (ValueError, AttributeError):
        return "HTTP 502"
    if not isinstance(detail, str):
        return "HTTP 502"
    status = re.fullmatch(
        r"OpenRouter HTTP ([45][0-9]{2})\. No answer released\.", detail
    )
    if status:
        code = status.group(1)
        return "provider_rate_limit" if code == "429" else "provider_http_" + code
    if detail.startswith("Free model timed out."):
        return "provider_timeout"
    if detail.startswith("Free model unavailable or returned an unsupported excerpt."):
        return "provider_unavailable_or_unsupported"
    return "HTTP 502"


async def probe(client, question):
    key, prompt, fact = question
    try:
        async with asyncio.timeout(50):
            response = await client.post(
                URL,
                json={
                    "mode": "openrouter",
                    "question": prompt,
                    "allow_local_fallback": False,
                },
            )
            if response.status_code != 200:
                return failure(response)
            return grade(response.json(), key, fact)
    except (httpx.TimeoutException, TimeoutError):
        return "timeout"
    except httpx.HTTPError:
        return "connection_error"
    except (TypeError, ValueError, KeyError, AttributeError):
        return "invalid_reply"


async def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--minutes", required=True, type=int, choices=[60])
    parser.parse_args()
    folder = ROOT / "reports"
    folder.mkdir(exist_ok=True)
    start = datetime.now(UTC)
    path = folder / f"provider-window-{start:%Y%m%d-%H%M%S}.json"
    partial = path.with_suffix(".partial.json")
    clock = asyncio.get_running_loop().time
    rows = []
    # Each sample is ten minutes apart. Close the idle loopback connection
    # immediately so it cannot be reset between samples on Windows.
    async with httpx.AsyncClient(
        trust_env=False,
        follow_redirects=False,
        timeout=50,
        limits=httpx.Limits(max_keepalive_connections=0),
    ) as client:
        t0 = clock()
        for i in range(7):
            offset = i * 600
            await asyncio.sleep(max(0, t0 + offset - clock()))
            before = clock()
            question = QUESTIONS[i % len(QUESTIONS)]
            status, ms = "missed", None
            if before - t0 - offset < 1:
                status = await probe(client, question)
                ms = round((clock() - before) * 1000, 3)
            rows.append(
                {
                    "offset_s": offset,
                    "actual_s": round(before - t0, 3),
                    "topic": question[0],
                    "result": status,
                    "ms": ms,
                }
            )
            report = {
                "scope": "Free OpenRouter via Northstar, strict synthetic handbook samples, no fallback",
                "start_utc": start.isoformat(),
                "end_utc": datetime.now(UTC).isoformat(),
                "complete": i == 6,
                "interval_s": 600,
                "deadline_s": 50,
                "samples": rows,
                "summary": summarize(rows),
            }
            temp = path.with_suffix(".tmp")
            temp.write_text(
                json.dumps(report, indent=2, allow_nan=False) + "\n", encoding="utf8"
            )
            temp.replace(partial)
            print(offset, status, ms, flush=True)
        partial.replace(path)
        if report["summary"]["passed"] != len(rows):
            raise SystemExit(1)


if __name__ == "__main__":
    asyncio.run(main())
