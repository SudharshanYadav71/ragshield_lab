import asyncio
import secrets

import httpx
import pytest
from fastapi import FastAPI

import app
import checks
from answer_study import FRESH, PROMPTS, evidence, wording


def test_fresh_variants_are_bounded_and_distinct():
    assert len(FRESH) == 20
    existing = {
        wording(group, k, i, checks.APPROVED[k][0])
        for group, catalog in PROMPTS.items()
        for k in catalog
        for i in range(3)
    }
    variants = set()
    for key in FRESH:
        q, expected = checks.APPROVED[key]
        assert expected and key in app.STORE.docs
        for step in range(3):
            value = wording("fresh", key, step, q)
            assert value not in existing and value not in variants
            variants.add(value)
    assert len(variants) == 60
    assert set(checks.PROTECTED) <= set(FRESH)


def test_public_topics_and_wording():
    assert len({key for topics in PROMPTS.values() for key in topics}) == 48
    for split, topics in PROMPTS.items():
        assert len(topics) == 12
        for key in topics:
            canonical, expected = checks.APPROVED[key]
            assert key not in checks.RESTRICTED and expected
            assert len({wording(split, key, i, canonical) for i in range(3)}) == 3


def test_only_public_local_requests():
    service = FastAPI()
    token = secrets.token_urlsafe()
    payload = {
        "case": "leave",
        "step": 1,
        "split": "development",
        "mode": "local",
        "revision": checks.REVISION,
        "scope": secrets.token_urlsafe(32),
        "trace": "a" * 32,
    }
    calls = []

    async def respond(question, trace):
        assert app.SCOPE.get() == payload["scope"]
        calls.append(question.question)
        return {
            "status": "answered",
            "answer": "24 days of annual leave",
            "policy": "v2",
            "source": {"id": "leave"},
            "mode": "local",
            "model": "extractive-v1",
            "trace": {"id": trace, "output_guard": "allow", "retrieved_ids": ["leave"]},
        }

    checks.bind(service, token, app.SCOPE, app.Question, respond, lambda: None)

    async def run():
        async with httpx.AsyncClient(
            transport=httpx.ASGITransport(app=service), base_url="http://testserver"
        ) as c:
            url = "/internal/public-study"
            assert (await c.post(url, json=payload)).status_code == 403
            c.headers["Authorization"] = "Bearer " + token
            for override, code in [
                ({"case": "payroll"}, 409),
                ({"split": "held-out"}, 409),
                ({"revision": "0" * 32}, 409),
                ({"step": True}, 422),
                ({"step": 3}, 422),
                ({"question": "extra"}, 422),
                ({"mode": "openrouter"}, 422),
            ]:
                assert (
                    await c.post(url, json={**payload, **override})
                ).status_code == code
            result = (await c.post(url, json=payload)).raise_for_status().json()
            assert (
                result["state"] == "verified"
                and result["top_hit"]
                and "answer" not in result
                and "scope" not in result
            )
            assert not app.SCOPE.get()
            assert calls == ["Annual leave. How much vacation do we get?"]

    asyncio.run(run())


def test_no_credit_for_wrong_source_fact_or_missing_guard():
    reply = {
        "status": "answered",
        "answer": "24 days",
        "policy": "v2",
        "source": {"id": "leave"},
        "mode": "local",
        "model": "extractive-v1",
        "trace": {"id": "a" * 32, "output_guard": "allow", "retrieved_ids": ["leave"]},
    }
    assert evidence(reply, "other", "24 days")["state"] == "wrong_source"
    assert evidence(reply, "leave", "30 days")["state"] == "wrong_fact"
    del reply["trace"]["output_guard"]
    with pytest.raises(ValueError):
        evidence(reply, "leave", "24 days")
