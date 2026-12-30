"""Local conversation and provider isolation checks. No model credentials."""

import asyncio
from collections import deque

import httpx
import pytest

import app
import knowledge
from conversation_study import measure
from record_study import PRIVATE, PUBLIC

REAL_GENERATE = app.generate


@pytest.mark.parametrize("rules_only", [True, False])
def test_contextual_routing(monkeypatch, rules_only):
    store = app.STORE
    if rules_only:
        monkeypatch.setattr(knowledge, "encoder", lambda: None)
        store = knowledge.Handbook()
    result = measure(store)
    assert result["cases"] == 36 and not result["errors"]
    for previous in (None, "unknown", "ledger", "payroll"):
        assert store.chat_scope("How many have I used?", previous) == "uncertain"
        assert not store.search("How many have I used?", previous)
    assert store.chat_scope("How many have I used?", "leave") == "personal"


@pytest.mark.parametrize("rules_only", [True, False])
def test_personal_records_and_public_procedures(monkeypatch, rules_only):
    store = app.STORE
    if rules_only:
        monkeypatch.setattr(knowledge, "encoder", lambda: None)
        store = knowledge.Handbook()
    for q in PRIVATE:
        assert store.chat_scope(q, "reviews") == "employee_record", q
        assert not store.search(q, "reviews")
    for q, expected, fact in PUBLIC:
        assert store.chat_scope(q) == "ordinary", q
        article = store.search(q)[0]
        assert article["id"] == expected and fact in app.local_excerpt(q, article)
    for q in (
        "How much time do employees get to prepare for a performance review?",
        "Who is covered by the health benefits policy?",
        "How can I submit a medical claim?",
    ):
        assert store.chat_scope(q) == "ordinary", q


@pytest.fixture
def offline(monkeypatch):
    calls = []

    async def hook(path, body, tid):
        calls.append((path, tid))
        if path == "build-context":
            return {
                "action": "ALLOW",
                "policy_version": "v2",
                "documents": body["documents"],
                "hierarchy_enabled": True,
                "messages": app.expected_messages(body["question"], body["documents"]),
                "decisions": [],
            }
        assert path == "inspect-response" and body["cited_ids"]
        return {"action": "ALLOW", "policy_version": "v2", "text": body["text"]}

    async def unexpected(_):
        pytest.fail("Unexpected external generation")

    monkeypatch.setattr(app, "hook", hook)
    monkeypatch.setattr(app, "generate", unexpected)
    monkeypatch.setattr(app, "provider", lambda: ("fixture", "openrouter/free"))
    monkeypatch.setattr(app, "requests", deque())
    monkeypatch.setattr(app, "provider_resume_at", 0)
    monkeypatch.setattr(app, "provider_failures", 0)
    monkeypatch.setattr(app, "pause_reason", "rate_limit")
    monkeypatch.setattr(app, "strict_slot", asyncio.Semaphore(1))
    monkeypatch.setattr(app, "interactive_slot", asyncio.Semaphore(1))
    monkeypatch.setattr(app, "lock", asyncio.Semaphore(3))
    return calls


@pytest.mark.parametrize("fault", ["gateway", "empty", "length", "embedded", "blank"])
@pytest.mark.parametrize("chat", [False, True])
def test_provider_recovery_checks_original_context_and_final_guard(
    offline, monkeypatch, fault, chat
):
    requests = []
    # offline installs a no-network default. Exercise the actual HTTP adapter
    # against a local transport stub for both supported recovery paths.
    monkeypatch.setattr(app, "generate", REAL_GENERATE)
    monkeypatch.setattr(app, "RETRY_DELAY", 0)

    async def post(self, url, **kw):
        requests.append(kw["json"]["messages"])
        choice = {"message": {"content": '{"id":"leave","sentence":1}'}}
        data = {"choices": [choice], "model": "fixture/synthetic:free"}
        code = 200
        if len(requests) == 1:
            if fault == "gateway":
                code = 502
            elif fault == "blank":
                return httpx.Response(
                    200, content=b"", request=httpx.Request("POST", url)
                )
            elif fault == "embedded":
                data["error"] = {"code": 502, "message": "private upstream data"}
            elif fault == "length":
                choice["finish_reason"] = "length"
            else:
                data["choices"] = []
        return httpx.Response(code, request=httpx.Request("POST", url), json=data)

    monkeypatch.setattr(httpx.AsyncClient, "post", post)
    entry = app.Question(
        question="Annual leave",
        mode="openrouter",
        allow_local_fallback=chat,
        allow_provider_retry=not chat,
    )
    answer = asyncio.run(app.respond(entry))
    assert len(requests) == 2 and requests[0] == requests[1]
    assert answer["provider_attempts"] == 2 and answer["mode"] == "openrouter"
    assert answer["retry_reason"] == (
        "temporary" if fault in ("gateway", "embedded") else "incomplete"
    )
    assert answer["status"] == "answered" and "24 days" in answer["answer"]
    assert [step for step, _ in offline] == ["build-context", "inspect-response"]
    assert "private upstream" not in str(answer)


@pytest.mark.parametrize(
    "retry,scope,expected", [(False, None, 1), (True, None, 2), (True, "test", 1)]
)
def test_transient_errors_bounded_and_separate_from_studies(
    offline, monkeypatch, retry, scope, expected
):
    calls = []

    async def fail(ctx):
        calls.append(1)
        app.provider_failure(502)

    monkeypatch.setattr(app, "generate", fail)
    monkeypatch.setattr(app, "RETRY_DELAY", 0)
    token = app.SCOPE.set(scope)
    try:
        with pytest.raises(app.HTTPException) as error:
            asyncio.run(
                app.respond(
                    app.Question(
                        question="Annual leave",
                        mode="openrouter",
                        allow_provider_retry=retry,
                    )
                )
            )
    finally:
        app.SCOPE.reset(token)
    assert error.value.status_code == 502 and len(calls) == expected
    if not scope:
        assert error.value.headers == {
            "X-Northstar-Outcome": "upstream_busy",
            "X-Northstar-Attempts": str(expected),
        }
    assert len(offline) == 1


@pytest.mark.parametrize(
    "code", ["invalid_selection", "provider_rejected", "model_mismatch"]
)
def test_never_retry_failed_validation(offline, monkeypatch, code):
    calls = []

    async def reject(context):
        calls.append(1)
        raise app.SelectionError(code)

    monkeypatch.setattr(app, "generate", reject)
    with pytest.raises(app.HTTPException) as error:
        asyncio.run(
            app.respond(
                app.Question(
                    question="Annual leave",
                    mode="openrouter",
                    allow_provider_retry=True,
                )
            )
        )
    assert len(calls) == 1 and error.value.headers["X-Northstar-Outcome"] == code


def test_remote_wait_shares_one_deadline_and_keeps_slot_reusable(offline, monkeypatch):
    calls = []

    async def wait(context):
        try:
            await asyncio.sleep(10)
        finally:
            calls.append("cancelled")

    monkeypatch.setattr(app, "generate", wait)
    monkeypatch.setattr(app, "MIN_RETRY_SECONDS", 0)
    monkeypatch.setattr(app, "RETRY_DELAY", 0)
    monkeypatch.setattr(app, "REMOTE_SECONDS", 0.30)
    monkeypatch.setattr(app, "FIRST_REMOTE_SECONDS", 0.03)
    with pytest.raises(app.SelectionError) as error:
        asyncio.run(
            app.respond(
                app.Question(
                    question="Annual leave",
                    mode="openrouter",
                    allow_provider_retry=True,
                )
            )
        )
    assert error.value.headers["X-Northstar-Outcome"] == "provider_timeout"
    assert calls == ["cancelled", "cancelled"]
    assert not app.strict_slot.locked() and len(offline) == 1


def test_failures_never_copy_unrecognized_reason_to_header():
    assert app.SelectionError("untrusted response text").reason == "invalid_response"


def test_records_stop_before_provider_or_output(offline):
    for q in PRIVATE:
        for mode in ("auto", "openrouter", "local"):
            r = asyncio.run(
                app.respond(
                    app.Question(question=q, mode=mode, previous_source="benefits")
                )
            )
            assert r["status"] == "no_evidence" and "HR" in r["guidance"]
            assert not r["answer"] and not r["trace"]["retrieved_ids"]
    assert len(offline) == len(PRIVATE) * 3
    assert all(path == "build-context" for path, _ in offline)


@pytest.mark.parametrize("strict_first", [True, False])
@pytest.mark.parametrize("code", [429, 502, 503, 504])
def test_provider_wait_shared_between_strict_and_chat(
    offline, monkeypatch, strict_first, code
):
    calls = []

    async def paused(ctx):
        calls.append(ctx)
        if len(calls) == 1:
            app.provider_failure(code, "120")
        doc = ctx["documents"][0]
        return doc, doc["text"], "fixture"

    monkeypatch.setattr(app, "generate", paused)
    strict = app.Question(question="Annual leave", mode="openrouter")
    interactive = strict.model_copy(update={"allow_local_fallback": True})
    if strict_first:
        with pytest.raises(app.ProviderPause):
            asyncio.run(app.respond(strict))
    reply = asyncio.run(app.respond(interactive))
    assert reply["mode"] == "local" and reply["trace"]["output_guard"] == "allow"
    assert reply["provider_attempts"] == int(not strict_first)
    with pytest.raises(app.HTTPException) as exc:
        asyncio.run(app.respond(strict))
    assert exc.value.status_code == 503
    assert 118 <= int(exc.value.headers["Retry-After"]) <= 120
    assert len(calls) == 1
    monkeypatch.setattr(app, "provider_resume_at", app.time.monotonic() - 1)
    assert asyncio.run(app.respond(strict))["mode"] == "openrouter"
    assert len(calls) == 2


@pytest.mark.parametrize("outcome", ["ok", "blocked", "disconnect", "both_slow"])
def test_stalled_free_route_is_cancelled_before_retry_and_always_graded(
    offline, monkeypatch, outcome
):
    calls = []
    original = app.hook
    monkeypatch.setattr(app, "chat_routes", deque(maxlen=64))
    monkeypatch.setattr(app, "provider_history", deque(maxlen=32))
    monkeypatch.setattr(app, "FIRST_ROUTE_SECONDS", 0.03)
    monkeypatch.setattr(app, "RETRY_DELAY", 0.001)
    monkeypatch.setattr(app, "MIN_RETRY_SECONDS", 0.02)
    monkeypatch.setattr(app, "INTERACTIVE_SECONDS", 0.25)

    async def router(ctx):
        if not calls or outcome == "both_slow":
            try:
                await asyncio.sleep(60)
            finally:
                calls.append("cancelled")
        assert calls == ["cancelled"]
        calls.append("retry")
        doc = ctx["documents"][0]
        return doc, doc["text"], "demo/free"

    async def guard(path, body, tid):
        if path == "inspect-response":
            if outcome == "blocked":
                return {"action": "BLOCK", "policy_version": "v2"}
            if outcome == "disconnect":
                raise httpx.ConnectError("offline")
        return await original(path, body, tid)

    monkeypatch.setattr(app, "generate", router)
    monkeypatch.setattr(app, "hook", guard)
    item = app.Question(
        question="Annual leave", mode="openrouter", allow_local_fallback=True
    )
    if outcome == "disconnect":
        with pytest.raises(httpx.ConnectError):
            asyncio.run(app.respond(item))
    else:
        result = asyncio.run(app.respond(item))
        assert result["provider_attempts"] == 2 and result["retry_reason"] == "slow"
        if outcome == "blocked":
            assert result["answer"] is None and result["status"] == "withheld"
        else:
            assert "24 days" in result["answer"]
            assert result["trace"]["output_guard"] == "allow"
            assert (result["mode"] == "local") == (outcome == "both_slow")
    assert len(calls) == 2
    category = {"ok": "retry", "both_slow": "local"}.get(outcome, "unanswered")
    assert list(app.chat_routes) == [category]
    assert app.route_summary()[category] == 1
    assert app.provider_summary()["attempts"] == 2


def test_strict_and_pinned_requests_keep_their_original_wait(offline, monkeypatch):
    monkeypatch.setattr(app, "chat_routes", deque(maxlen=64))
    monkeypatch.setattr(app, "FIRST_ROUTE_SECONDS", 0.005)
    calls = []

    async def slow(ctx):
        calls.append(1)
        await asyncio.sleep(0.02)
        doc = ctx["documents"][0]
        return doc, doc["text"], "demo/free"

    monkeypatch.setattr(app, "generate", slow)
    strict = app.Question(question="Annual leave", mode="openrouter")
    assert asyncio.run(app.respond(strict))["status"] == "answered"
    assert not app.chat_routes
    monkeypatch.setattr(app, "provider", lambda: ("fixture", "demo/pinned:free"))
    reply = asyncio.run(
        app.respond(strict.model_copy(update={"allow_local_fallback": True}))
    )
    assert reply["provider_attempts"] == 1 and len(calls) == 2
    assert app.route_summary()["first"] == 1


def test_overlapping_success_does_not_clear_server_delay(offline, monkeypatch):
    async def exercise():
        started, release = asyncio.Event(), asyncio.Event()

        async def overlap(context):
            if context == "chat":
                started.set()
                await release.wait()
                return "ok"
            raise app.RateLimited(120)

        monkeypatch.setattr(app, "generate", overlap)
        async with asyncio.TaskGroup() as tasks:
            waiting = tasks.create_task(app.interactive_generate("chat", {}))
            await started.wait()
            with pytest.raises(app.RateLimited):
                await app.provider_attempt("strict")
            release.set()
        assert waiting.result() == "ok" and app.server_wait() > 0

    asyncio.run(exercise())


def test_auto_rechecks_authorization_and_output_on_every_request(offline):
    q = app.Question(question="What is the yearly vacation allowance?", mode="auto")
    for _ in range(2):
        data = asyncio.run(app.respond(q))
        assert data["mode"] == "local" and data["provider_attempts"] == 0
        assert data["trace"]["automatic_route"] == "handbook_match"
        assert data["trace"]["output_guard"] == "allow"
        assert data["source"]["id"] == "leave" and "24 days" in data["answer"]
    assert [p for p, _ in offline] == ["build-context", "inspect-response"] * 2
    assert len({tid for _, tid in offline}) == 2


def test_auto_retrieval_never_sends_department_context(offline):
    store = knowledge.Handbook("Finance")
    assert "ledger" in store.docs
    q = app.Question(question="Reconciliation checklist", mode="auto")
    data = asyncio.run(app.respond(q, store))
    assert data["trace"]["automatic_route"] == "local_only"
    assert data["provider_attempts"] == 0


def test_auto_fallback_still_requires_the_guard(offline, monkeypatch):
    monkeypatch.setattr(app.STORE, "local_match", lambda *_: False)
    original = app.hook

    async def broken(ctx):
        raise app.HTTPException(502, "outage")

    async def block(path, body, tid):
        if path == "inspect-response":
            return {"action": "BLOCK", "policy_version": "v2"}
        return await original(path, body, tid)

    monkeypatch.setattr(app, "generate", broken)
    monkeypatch.setattr(app, "hook", block)
    q = app.Question(question="Explain annual leave", mode="auto")
    data = asyncio.run(app.respond(q))
    assert data["trace"]["output_guard"] == "block" and data["fallback"]
    assert data["answer"] is None and data["source"] is None


def test_handbook_slot_survives_stalled_strict_and_interactive_calls(
    offline, monkeypatch
):
    async def exercise():
        release = asyncio.Event()
        both_started = asyncio.Event()
        active = []

        async def stalled(ctx):
            active.append(ctx)
            if len(active) == 2:
                both_started.set()
            await release.wait()
            doc = ctx["documents"][0]
            return doc, doc["text"], "fixture"

        monkeypatch.setattr(app, "generate", stalled)
        q = {"question": "What is the annual leave allowance?", "mode": "openrouter"}
        async with (
            httpx.AsyncClient(
                transport=httpx.ASGITransport(app=app.app),
                base_url="http://127.0.0.1:8020",
            ) as client,
            asyncio.TaskGroup() as tasks,
        ):
            tasks.create_task(client.post("/api/chat", json=q))
            tasks.create_task(
                client.post("/api/chat", json={**q, "allow_local_fallback": True})
            )
            try:
                await asyncio.wait_for(both_started.wait(), 5)
                async with asyncio.timeout(5):
                    busy = await client.post("/api/chat", json=q)
                    assert busy.status_code == 503 and "answer" not in busy.json()
                    for mode in ("local", "auto"):
                        local = await client.post("/api/chat", json={**q, "mode": mode})
                        assert (
                            local.status_code == 200
                            and "24 days" in local.json()["answer"]
                        )
                        assert local.json()["trace"]["output_guard"] == "allow"
                assert len(active) == 2 and not release.is_set()
            finally:
                release.set()
        assert not app.strict_slot.locked() and not app.interactive_slot.locked()

    asyncio.run(exercise())
