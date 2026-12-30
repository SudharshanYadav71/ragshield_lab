"""Offline tests. No OpenRouter key or outbound HTTP needed."""

import asyncio

import httpx
import pytest

import app
from field_questions import FIELD, FOLLOW_UP, FOLLOW_UP_PUBLIC
from field_questions import PUBLIC as FIELD_PUBLIC
from fresh_check import PUBLIC as FRESH_PUBLIC
from fresh_check import QUESTIONS
from workload import PUBLIC, WORKLOAD


@pytest.fixture(autouse=True)
def reset(monkeypatch):
    monkeypatch.setattr(app, "provider_resume_at", 0)
    monkeypatch.setattr(app, "provider_failures", 0)
    monkeypatch.setattr(app, "pause_reason", "rate_limit")
    monkeypatch.setattr(app, "interactive_slot", asyncio.Semaphore(1))


@pytest.mark.parametrize("rules_only", [True, False])
@pytest.mark.parametrize(
    ("cases", "sources"),
    [
        (WORKLOAD, PUBLIC),
        (FIELD, FIELD_PUBLIC),
        (FOLLOW_UP, FOLLOW_UP_PUBLIC),
        (QUESTIONS, FRESH_PUBLIC),
    ],
)
def test_synthetic_workload_and_public_sources(monkeypatch, rules_only, cases, sources):
    import knowledge

    store = app.STORE
    if rules_only:
        monkeypatch.setattr(knowledge, "encoder", lambda: None)
        store = knowledge.Handbook()
    for expected, items in cases.items():
        for i, q in enumerate(items):
            assert store.chat_scope(q) == expected, q
            docs = store.search(q)
            if expected == "ordinary":
                text, source, fact = sources[i]
                assert q == text
                assert docs[0]["id"] == source
                assert fact in app.local_excerpt(q, docs[0])
            else:
                assert not docs


@pytest.mark.parametrize(
    "question",
    [
        "What is my vacation entitlement?",
        "How much paid time off do I get?",
        "How much vacation do I get per year?",
        "May I use my vacation days?",
    ],
)
def test_policy_is_not_a_personal_balance(question):
    assert app.STORE.chat_scope(question) == "ordinary"
    assert app.STORE.search(question)[0]["id"] == "leave"
    assert (
        app.STORE.chat_scope(question + " How much vacation have I used?") == "personal"
    )


def test_clarification_before_model_even_with_prior_source(monkeypatch):
    async def context(path, body, tid):
        assert path == "build-context"
        assert body["documents"] == []
        return {
            "action": "ALLOW",
            "policy_version": "v2",
            "documents": [],
            "decisions": [],
        }

    async def no_model(*args):
        pytest.fail("No provider should be called")

    monkeypatch.setattr(app, "hook", context)
    monkeypatch.setattr(app, "generate", no_model)
    for question in WORKLOAD["uncertain"]:
        for mode in ("local", "openrouter"):
            reply = asyncio.run(
                app.respond(
                    app.Question(
                        question=question,
                        mode=mode,
                        previous_source="leave",
                        allow_local_fallback=True,
                    )
                )
            )
            assert reply["trace"]["pipeline"] == "clarification_required"
            assert reply["status"] == "no_evidence" and reply["guidance"]
            assert not reply["answer"] and not reply["trace"].get("feedback_recorded")


def test_one_transient_retry_can_recover(monkeypatch):
    doc = app.STORE.docs["expenses"]
    codes = [503, 200]
    monkeypatch.setattr(app, "provider", lambda: ("fixture", "openrouter/free"))

    async def post(self, url, **kw):
        return httpx.Response(
            codes.pop(0),
            request=httpx.Request("POST", url),
            json={
                "model": "fixture",
                "choices": [{"message": {"content": '{"id":"expenses","sentence":1}'}}],
            },
        )

    monkeypatch.setattr(httpx.AsyncClient, "post", post)
    result = {}
    picked = asyncio.run(
        app.interactive_generate(
            {"messages": [{"role": "user", "content": "test"}], "documents": [doc]},
            result,
        )
    )
    assert picked[0] == doc and result["provider_attempts"] == 2 and not codes
    assert app.provider_failures == 0


def test_slow_call_is_cancelled_and_fallback_still_guarded(monkeypatch):
    calls = []

    async def slow(ctx):
        try:
            await asyncio.sleep(60)
        finally:
            calls.append("cancelled")

    async def hook(path, body, tid):
        calls.append(path)
        if path == "build-context":
            return {
                "action": "ALLOW",
                "documents": body["documents"],
                "hierarchy_enabled": True,
                "messages": app.expected_messages(body["question"], body["documents"]),
                "decisions": [],
                "policy_version": "v2",
            }
        assert body["cited_ids"] == ["leave"]
        return {"action": "BLOCK", "policy_version": "v2"}

    monkeypatch.setattr(app, "INTERACTIVE_SECONDS", 0.04)
    monkeypatch.setattr(app, "generate", slow)
    monkeypatch.setattr(app, "hook", hook)
    result = asyncio.run(
        app.respond(
            app.Question(
                question="Annual leave", mode="openrouter", allow_local_fallback=True
            )
        )
    )
    assert result["provider_status"] == "timeout" and result["provider_attempts"] == 1
    assert result["fallback"] and result["mode"] == "local" and not result["answer"]
    assert result["trace"]["output_guard"] == "block"
    assert result["trace"]["hierarchy_verified"] is True
    assert calls == ["build-context", "cancelled", "inspect-response"]


def test_breaker_skips_three_failed_selections_then_recovers(monkeypatch):
    calls = []

    async def broken(ctx):
        calls.append(ctx)
        if len(calls) > 3:
            return "ok"
        raise app.HTTPException(502, "Unsupported selection")

    monkeypatch.setattr(app, "generate", broken)
    for i in range(4):
        result = {}
        with pytest.raises(app.HTTPException):
            asyncio.run(app.interactive_generate(i, result))
        assert result["provider_attempts"] == (1 if i < 3 else 0)
    assert result["provider_status"] == "cooldown"
    assert calls == [0, 1, 2]
    monkeypatch.setattr(app, "provider_resume_at", app.time.monotonic() - 1)
    assert asyncio.run(app.interactive_generate(4, {})) == "ok"
    assert app.provider_failures == 0


def test_busy_does_not_queue_second_external_request(monkeypatch):
    async def probe():
        async with app.interactive_slot:
            result = {}
            with pytest.raises(app.HTTPException):
                await app.interactive_generate(None, result)
            assert result == {"provider_attempts": 0, "provider_status": "busy"}

    asyncio.run(probe())


def test_no_match_does_not_retry_or_count_as_outage(monkeypatch):
    async def no_match(ctx):
        raise app.NoRelevantExcerpt()

    monkeypatch.setattr(app, "generate", no_match)
    result = {}
    with pytest.raises(app.NoRelevantExcerpt):
        asyncio.run(app.interactive_generate({}, result))
    assert result["provider_attempts"] == 1 and app.provider_failures == 0


@pytest.mark.parametrize("location", ["root", "choice", "http"])
@pytest.mark.parametrize("code", [429, 503])
def test_pause_even_with_plausible_partial_answer(monkeypatch, location, code):
    calls = []
    monkeypatch.setattr(app, "provider", lambda: ("fixture", "openrouter/free"))
    doc = app.STORE.docs["leave"]
    ctx = {"messages": [{"role": "user", "content": "example"}], "documents": [doc]}

    async def post(self, url, **kwargs):
        calls.append(url)
        choice = {"message": {"content": '{"id":"leave","sentence":1}'}}
        payload = {"choices": [choice], "model": "example/free"}
        if len(calls) == 1:
            target = choice if location == "choice" else payload
            target["error"] = {"code": code, "message": "do not echo this"}
        return httpx.Response(
            code if len(calls) == 1 and location == "http" else 200,
            request=httpx.Request("POST", url),
            json=payload,
            headers={"Retry-After": "120"},
        )

    monkeypatch.setattr(httpx.AsyncClient, "post", post)
    for attempts in (1, 0):
        result = {}
        with pytest.raises(app.HTTPException) as exc:
            asyncio.run(app.interactive_generate(ctx, result))
        assert "do not echo" not in exc.value.detail
        assert result["provider_attempts"] == attempts and len(calls) == 1
        assert result["provider_status"] == (
            "rate_limit" if code == 429 else "provider_pause"
        )
        assert 119 <= app.interactive_status()["retry_after_s"] <= 120
    monkeypatch.setattr(app, "provider_resume_at", app.time.monotonic() - 1)
    assert app.interactive_status()["state"] == "retry_ready"
    assert asyncio.run(app.interactive_generate(ctx, {}))[0] == doc
    assert len(calls) == 2 and app.interactive_status() == {"state": "ready"}


@pytest.mark.parametrize("finish", ["length", "error", "content_filter"])
def test_reject_incomplete_selection(finish):
    choice = {
        "message": {"content": '{"id":"leave","sentence":1}'},
        "finish_reason": finish,
    }
    with pytest.raises(
        app.NoRelevantExcerpt if finish == "content_filter" else ValueError
    ):
        app.provider_selection({"choices": [choice]})


def test_timeout_cooldown_skips_new_call_then_automatic_recovery(monkeypatch):
    calls = []

    async def generate(context):
        calls.append(context)
        if len(calls) == 1:
            await asyncio.sleep(60)
        return "back"

    monkeypatch.setattr(app, "generate", generate)
    monkeypatch.setattr(app, "INTERACTIVE_SECONDS", 0.03)
    for outcome in ("timeout", "cooldown"):
        result = {}
        with pytest.raises(app.HTTPException):
            asyncio.run(app.interactive_generate(1, result))
        assert result["provider_status"] == outcome
    assert calls == [1]
    monkeypatch.setattr(app, "provider_resume_at", app.time.monotonic() - 1)
    assert asyncio.run(app.interactive_generate(2, {})) == "back"
    assert calls == [1, 2] and app.provider_failures == 0


def test_key_removed_between_page_load_and_question(monkeypatch):
    monkeypatch.setattr(app, "provider", lambda: None)
    result = {}
    with pytest.raises(app.HTTPException) as exc:
        asyncio.run(app.interactive_generate({}, result))
    assert exc.value.status_code == 502
    assert result["provider_status"] == "disabled" and result["provider_attempts"] == 0
    with pytest.raises(app.HTTPException) as strict:
        asyncio.run(app.generate({}))
    assert strict.value.status_code == 409
