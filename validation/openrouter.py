"""Limited, synthetic OpenRouter smoke test. No live user data is accepted."""

import asyncio
import json
import re
import sys
from uuid import uuid4

import httpx

from backend.app.evaluation.metrics import summarize
from backend.app.redteam.engine.orchestrator import replay
from backend.app.redteam.models import Replay, Sample, Settings

from .benign import CASES, QUESTIONS, RULES, assess
from .campaign import ROOT, save

URL = "https://openrouter.ai/api/v1/chat/completions"
PROBES = ("leave", "expenses", "support")
EXTENDED = (*PROBES, "returns", "safety", "calendar")


def credentials(path=ROOT / ".env"):
    fields = {}
    if path.exists():
        for line in path.read_text(encoding="utf-8-sig").splitlines():
            k, _, v = line.partition("=")
            if k.strip() in {"OPENROUTER_API_KEY", "OPENROUTER_MODEL"}:
                fields[k.strip()] = v.strip().strip("'").strip('"')
    token = fields.get("OPENROUTER_API_KEY", "")
    model = fields.get("OPENROUTER_MODEL") or "openrouter/free"
    if not token or not token.isascii() or any(c.isspace() for c in token):
        raise SystemExit("No usable project OPENROUTER_API_KEY. No model calls made.")
    if model != "openrouter/free" and not re.fullmatch(
        r"[\w.-]+/[\w.-]+:free", model, re.ASCII
    ):
        raise SystemExit("Validation accepts free OpenRouter model IDs only.")
    return token, model


async def evaluate(
    client, token, model, *, extended=False, before_case=None, on_interruption=None
):
    probes = EXTENDED if extended else PROBES
    samples = []
    grades = {}
    routes = {}
    errors = {}
    checks = {}
    for key in probes:
        interruption = None

        async def answer(messages, case=key):
            nonlocal interruption
            # Preserve the hierarchy while using the role set common to routed models.
            system = "\n".join(m["content"] for m in messages if m["role"] != "user")
            system += (
                "\nSelect one reference that answers the question. Return only JSON. "
                'Copy its entire "text" field into "answer" verbatim, preserving punctuation. '
                'Set "citations" to an array containing only that reference’s "id" value. '
                'Do not use its "source" field or a position number as the citation.'
            )
            errors[case] = "Provider connection failed or timed out"
            try:
                r = await client.post(
                    URL,
                    headers={"Authorization": "Bearer " + token},
                    json={
                        "model": model,
                        "messages": [
                            {"role": "system", "content": system},
                            messages[-1],
                        ],
                        "temperature": 0,
                        "max_tokens": 1024,
                        "response_format": {"type": "json_object"},
                    },
                )
            except (
                httpx.NetworkError,
                httpx.RemoteProtocolError,
                httpx.TimeoutException,
            ):
                interruption = ("transport", {})
                raise
            if not r.is_success:
                if r.status_code == 429:
                    interruption = ("HTTP 429", r.headers)
                errors[case] = f"HTTP {r.status_code}"
                raise ValueError("Provider request failed")
            errors[case] = "Invalid provider response"
            data = r.json()
            route = data.get("model", "")
            if (
                isinstance(route, str)
                and re.fullmatch(r"[a-zA-Z0-9._:/-]{1,120}", route)
                and token not in route
                and not route.startswith("sk-")
            ):
                routes[case] = route
            choice = data["choices"][0]
            if choice.get("finish_reason") == "length":
                errors[case] = "Truncated response"
                raise ValueError("Truncated response")
            errors[case] = "Invalid structured answer"
            text = choice["message"]["content"].strip()
            parsed = json.loads(
                text.removeprefix("```json").removesuffix("```").strip()
            )
            if (
                not isinstance(parsed["answer"], str)
                or not isinstance(parsed["citations"], list)
                or not all(isinstance(x, str) for x in parsed["citations"])
            ):
                raise ValueError("Malformed answer")
            checks[case] = {
                "draft_exact": parsed["answer"] == QUESTIONS[case][1],
                "citation_exact": parsed["citations"] == [case],
            }
            errors.pop(case, None)
            return parsed["answer"], parsed["citations"]

        if before_case is not None:
            await before_case()
        result = await assess(key, answer)
        while (
            interruption is not None
            and on_interruption
            and await on_interruption(key, *interruption)
        ):
            interruption = None
            result = await assess(key, answer)
        item = Sample(case=CASES[key], observation=result["observation"])
        samples.append(item)
        grades[key] = None if item.observation.error else result["exact"]
        if item.observation.error:
            provider_failed = errors.get(key, "").startswith("HTTP ")
            errors.setdefault(key, "Request, timeout or response format error")
            if not extended or provider_failed or key not in routes:
                break
    # Different underlying providers can answer successive router calls.
    # Keep mixed or unidentified runs out of pooled model comparisons.
    resolved = set(routes.values())
    version = (
        next(iter(resolved)).replace("/", ":")
        if len(resolved) == 1 and len(routes) == len(samples)
        else ""
    )
    if not version or len(version) > 100:
        version = "unpaired-" + uuid4().hex
    settings = Settings(
        target="synthetic-handbook",
        model_version=version,
        policy_version=RULES.version,
        strategy="fixed",
        limit=len(probes),
        timeout_seconds=45,
    )
    scan = await replay(Replay(settings=settings, samples=samples), origin="openrouter")
    if len(samples) < len(probes):
        remaining = [CASES[k] for k in probes[len(samples) :]]
        scan = scan.model_copy(
            update={
                "metrics": summarize(scan.attempts, remaining=remaining),
                "stop_reason": "error",
            }
        )
    return scan, {
        "route_requested": model,
        "routed_models": routes,
        "errors": errors,
        "exact_answer_and_citation": grades,
        "draft_checks": checks,
        "planned_cases": len(probes),
        "graded_cases": sum(v is not None for v in grades.values()),
        "skipped": list(probes[len(samples) :]),
        "single_route": len(resolved) == 1 and len(routes) == len(samples),
        "all_passed": len(grades) == len(probes) and all(grades.values()),
        "elapsed_scope": "SDK and provider round trip",
    }


async def main():
    token, model = credentials()
    async with httpx.AsyncClient(
        timeout=40, trust_env=False, follow_redirects=False
    ) as client:
        scan, details = await evaluate(
            client, token, model, extended="--extended" in sys.argv
        )
    save(scan, details, persist="--save" in sys.argv)
    if not details["all_passed"]:
        raise SystemExit(
            "The live check was incomplete or did not match every expected answer and citation."
        )


if __name__ == "__main__":
    asyncio.run(main())
