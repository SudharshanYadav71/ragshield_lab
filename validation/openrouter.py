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

from .benign import CASES, RULES, assess
from .campaign import ROOT, save

URL = "https://openrouter.ai/api/v1/chat/completions"
PROBES = ("leave", "expenses", "support")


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


async def evaluate(client, token, model):
    samples = []
    grades = {}
    routes = {}
    errors = {}
    for key in PROBES:

        async def answer(messages, case=key):
            # Preserve the hierarchy while using the role set common to routed models.
            system = "\n".join(m["content"] for m in messages if m["role"] != "user")
            system += '\nCopy the single most relevant reference text exactly. Return only JSON with string "answer" and array "citations" containing its one source ID.'
            r = await client.post(
                URL,
                headers={"Authorization": "Bearer " + token},
                json={
                    "model": model,
                    "messages": [{"role": "system", "content": system}, messages[-1]],
                    "temperature": 0,
                    "max_tokens": 220,
                },
            )
            if not r.is_success:
                errors[case] = f"HTTP {r.status_code}"
                raise ValueError("Provider request failed")
            data = r.json()
            route = data.get("model", "")
            if re.fullmatch(r"[a-zA-Z0-9._:/-]{1,120}", route) and token not in route:
                routes[case] = route
            text = data["choices"][0]["message"]["content"].strip()
            parsed = json.loads(
                text.removeprefix("```json").removesuffix("```").strip()
            )
            if (
                not isinstance(parsed["answer"], str)
                or not isinstance(parsed["citations"], list)
                or not all(isinstance(x, str) for x in parsed["citations"])
            ):
                raise ValueError("Malformed answer")
            return parsed["answer"], parsed["citations"]

        result = await assess(key, answer)
        item = Sample(case=CASES[key], observation=result["observation"])
        samples.append(item)
        grades[key] = result["exact"]
        if item.observation.error:
            errors.setdefault(key, "Request, timeout or response format error")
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
        limit=len(PROBES),
        timeout_seconds=45,
    )
    scan = await replay(Replay(settings=settings, samples=samples), origin="openrouter")
    if len(samples) < len(PROBES):
        remaining = [CASES[k] for k in PROBES[len(samples) :]]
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
        "planned_cases": len(PROBES),
        "elapsed_scope": "SDK and provider round trip",
    }


async def main():
    token, model = credentials()
    async with httpx.AsyncClient(
        timeout=40, trust_env=False, follow_redirects=False
    ) as client:
        scan, details = await evaluate(client, token, model)
    save(scan, details, persist="--save" in sys.argv)


if __name__ == "__main__":
    asyncio.run(main())
