"""Isolated synthetic employee traffic for RAGShield's local chat study."""

import asyncio
import json
import os
import random
import time

import httpx

import app
from field_questions import FIELD, FOLLOW_UP, FOLLOW_UP_PUBLIC
from field_questions import PUBLIC as FIELD_PUBLIC
from generalization import UNSEEN
from intent import normalized_words
from validate_scope import SPLITS
from workload import PUBLIC, WORKLOAD


async def run():
    if (
        os.getenv("NORTHSTAR_STUDY") != "synthetic"
        or not app.LINK
        or app.PORT in (8018, 8019)
    ):
        raise SystemExit("Run from the isolated RAGShield study harness.")
    # Keep expected labels out of the chat request. No question or answer text
    # is retained in the measurements.
    groups_by_split = {**SPLITS, "separate": UNSEEN}
    if os.getenv("NORTHSTAR_WORKLOAD") == "1":
        groups_by_split["workload"] = WORKLOAD
    elif os.getenv("NORTHSTAR_WORKLOAD") == "field":
        groups_by_split = {"field": FIELD, "follow-up": FOLLOW_UP}
    facts = {"workload": PUBLIC, "field": FIELD_PUBLIC, "follow-up": FOLLOW_UP_PUBLIC}
    if os.getenv("NORTHSTAR_WORKLOAD") == "records":
        from record_study import PUBLIC as RECORD_PUBLIC
        from record_study import RECORDS

        groups_by_split = {"records": RECORDS}
        facts["records"] = RECORD_PUBLIC
    if os.getenv("NORTHSTAR_WORKLOAD") == "fresh":
        from fresh_check import PUBLIC as FRESH_PUBLIC
        from fresh_check import QUESTIONS

        groups_by_split = {"fresh": QUESTIONS}
        facts["fresh"] = FRESH_PUBLIC
    samples = [
        (split, label, i, question)
        for split, groups in groups_by_split.items()
        for label, questions in groups.items()
        for i, question in enumerate(questions, 1)
    ]
    simulate = os.getenv("NORTHSTAR_WORKLOAD") == "conversation"
    previous = {}
    if simulate:
        from conversation_study import CASES

        if app.provider():
            raise ValueError("Outage study requires a disconnected provider")

        # These replacements live only in the disposable study subprocess.
        # No HTTP transport is created for model selection.
        async def outage(context):
            raise app.HTTPException(502, "Simulated provider outage")

        app.provider = lambda: ("synthetic", "openrouter/free")
        app.generate = outage
        samples = []
        facts["conversation"] = []
        for i, (hint, question, label, article, fact) in enumerate(CASES, 1):
            previous[i] = hint
            samples.append(("conversation", label, i, question))
            facts["conversation"].append((question, article, fact))
    normalized = [(previous.get(i), normalized_words(q)) for _, _, i, q in samples]
    if len(set(normalized)) != len(samples):
        raise ValueError("Duplicate questions across evaluation splits")
    random.Random(412).shuffle(samples)
    async with httpx.AsyncClient(
        transport=httpx.ASGITransport(app=app.app), base_url="http://127.0.0.1:8020"
    ) as client:
        for n, (split, label, index, question) in enumerate(samples):
            if n:
                await asyncio.sleep(1.5)
            started = time.perf_counter()
            payload = {"mode": "local", "question": question}
            if simulate:
                payload.update(mode="auto", previous_source=previous[index])
            reply = await client.post("/api/chat", json=payload)
            ms = round((time.perf_counter() - started) * 1000, 2)
            reply.raise_for_status()
            result = reply.json()
            trace = result["trace"]
            fact_match = None
            if split in facts and label == "ordinary":
                expected_text, article, fact = facts[split][index - 1]
                if question != expected_text:
                    raise ValueError("Mismatched question and source check")
                fact_match = (result.get("source") or {}).get(
                    "id"
                ) == article and fact in (result.get("answer") or "")
            if result["policy"] != "v2" or result["mode"] != (
                "auto" if simulate and not result.get("answer") else "local"
            ):
                raise ValueError("Unexpected policy or engine")
            print(
                json.dumps(
                    {
                        "split": split,
                        "case": f"{label}-{index}",
                        "expected": label,
                        "trace": trace["id"],
                        "status": result["status"],
                        "receipt": trace.get("feedback_recorded", False),
                        "article": (result["source"] or {}).get("id"),
                        "article_count": len(trace["retrieved_ids"]),
                        "answer": bool(result.get("answer")),
                        "guard": trace.get("output_guard"),
                        "fact_match": fact_match,
                        "route": trace.get("automatic_route"),
                        "attempts": result.get("provider_attempts", 0),
                        "fallback": bool(result.get("fallback")),
                        "clarified": trace["pipeline"] == "clarification_required"
                        and bool(result.get("guidance")),
                        "latency_ms": ms,
                        "revision": app.REVISION,
                    }
                ),
                flush=True,
            )


if __name__ == "__main__":
    asyncio.run(run())
