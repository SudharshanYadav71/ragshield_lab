"""Small opt-in free-model check. Record timings and outcomes only."""

import asyncio
import json
import time
from datetime import UTC, datetime

import httpx

from .availability import QUESTIONS, ROOT, URL
from .provider_window import failure, grade


def outcome(data, key, expected, *, interactive):
    if not interactive or not data.get("fallback"):
        return grade(data, key, expected)
    trace = data.get("trace") or {}
    if (
        data.get("mode") == "local"
        and data.get("model") == "extractive-v1"
        and data.get("status") == "answered"
        and data.get("policy") == "v2"
        and (data.get("source") or {}).get("id") == key
        and expected in (data.get("answer") or "")
        and trace.get("question") == trace.get("output_guard") == "allow"
        and trace.get("pipeline") == "approved_answer"
        and key in (trace.get("retrieved_ids") or [])
    ):
        return "guarded_local_fallback"
    return "unverified"


async def sample(client, question, *, interactive, recover=False):
    key, prompt, fact = question
    row = {
        "synthetic_case": key,
        "interactive": interactive,
        "utc": datetime.now(UTC).isoformat(),
    }
    start = time.monotonic()
    try:
        async with asyncio.timeout(50):
            res = await client.post(
                URL,
                json={
                    "question": prompt,
                    "mode": "openrouter",
                    "allow_local_fallback": interactive,
                    **({"allow_provider_retry": True} if recover else {}),
                },
            )
            row["http_status"] = res.status_code
            if res.status_code != 200:
                row["result"] = failure(res)
                attempts = res.headers.get("X-Northstar-Attempts")
                if attempts in ("0", "1", "2"):
                    row["provider_attempts"] = int(attempts)
                wait = res.headers.get("Retry-After")
                if wait and wait.isascii() and wait.isdigit() and len(wait) <= 8:
                    row["retry_after_s"] = int(wait)
                return row
            data = res.json()
            row["result"] = outcome(data, key, fact, interactive=interactive)
            for name in ("provider_attempts", "provider_ms", "retry_after_s"):
                if type(data.get(name)) is int:
                    row[name] = data[name]
            if data.get("retry_reason") in ("slow", "temporary", "incomplete"):
                row["retry_reason"] = data["retry_reason"]
            if data.get("provider_status") in {
                "timeout",
                "verified_selection",
                "busy",
                "rate_limit",
                "no_match",
                "unavailable",
                "cooldown",
                "disabled",
                "provider_pause",
            }:
                row["provider_status"] = data["provider_status"]
    except (httpx.HTTPError, TimeoutError, ValueError, AttributeError, TypeError):
        row["result"] = "check_error"
    finally:
        row["elapsed_ms"] = round((time.monotonic() - start) * 1000)
    return row


async def main():
    async with httpx.AsyncClient(trust_env=False, timeout=49) as client:
        status = await client.get(URL.rsplit("/", 1)[0] + "/status")
        status.raise_for_status()
        info = status.json()
        if not info.get("openrouter") or info.get("policy") != "v2":
            raise SystemExit("Linked v2 and a free OpenRouter model are required.")
        if info.get("interactive_provider", {}).get("state") not in {
            "ready",
            "retry_ready",
        }:
            raise SystemExit("Provider busy or paused. No sample sent.")
        rows = [await sample(client, QUESTIONS[0], interactive=True)]
        first = rows[0]
        if first.get("provider_status") in {"rate_limit", "provider_pause", "disabled"}:
            print("Provider unavailable. Skipping the strict check.")
        else:
            if first.get("retry_after_s"):
                # During the timeout pause, chat should use a guarded local
                # response without a new external request.
                rows.append(await sample(client, QUESTIONS[2], interactive=True))
                await asyncio.sleep(first["retry_after_s"] + 1)
            rows.append(await sample(client, QUESTIONS[1], interactive=False))
    path = (
        ROOT
        / "reports"
        / ("provider-recovery-" + datetime.now(UTC).strftime("%Y%m%d-%H%M%S") + ".json")
    )
    path.parent.mkdir(exist_ok=True)
    path.write_text(json.dumps(rows, indent=2) + "\n", encoding="utf8")
    print(path.name, rows)
    if not all(r["result"] == "pass" for r in rows) or rows[-1]["interactive"]:
        raise SystemExit(
            "Some samples lacked a verified live answer. See the separate outcomes."
        )


if __name__ == "__main__":
    asyncio.run(main())
