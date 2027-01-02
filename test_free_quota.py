"""Free model quota and protected chat regressions. All upstream traffic is mocked."""

import asyncio
import json
from collections import deque

import httpx
import pytest

import app

RESET = 1798675200
QUESTION = {
    "question": "How many days of annual leave do full-time employees receive per year?",
    "mode": "openrouter",
    "allow_provider_retry": True,
    "allow_local_fallback": False,
}


@pytest.mark.parametrize("field", ["tool_calls", "function_call"])
def test_selection_rejects_mixed_tool_and_text(field):
    choice = {
        "message": {
            "content": '{"id":"leave","sentence":1}',
            field: [{"name": "unused"}],
        }
    }
    with pytest.raises(ValueError):
        app.provider_selection({"choices": [choice]})


@pytest.mark.parametrize("model", ["openrouter/free", "fixture/pinned:free"])
def test_latency_preference_only_for_dynamic_chat(monkeypatch, protected, model):
    monkeypatch.setattr(app, "provider", lambda: ("fixture", model))
    seen = []

    def provider(req):
        if req.url.path.endswith("/key"):
            return usage(12)
        data = json.loads(req.content)
        seen.append(data)
        assert data["model"] == model and "models" not in data
        return httpx.Response(
            200,
            json={
                "model": "fixture/pinned:free",
                "choices": [{"message": {"content": '{"id":"leave","sentence":1}'}}],
            },
        )

    upstream(monkeypatch, provider)

    async def exercise():
        async with client() as c:
            result = (await c.post("/api/chat", json=QUESTION)).json()
            assert (
                result["mode"] == "openrouter"
                and result["trace"]["output_guard"] == "allow"
            )
        assert (
            seen[0].get("provider") == {"preferred_max_latency": {"p90": 5}}
            if model == "openrouter/free"
            else "provider" not in seen[0]
        )
        token = app.SCOPE.set("review")
        try:
            await app.generate(
                {
                    "documents": [app.STORE.docs["leave"]],
                    "messages": app.expected_messages(
                        "Annual leave", [app.STORE.docs["leave"]]
                    ),
                }
            )
        finally:
            app.SCOPE.reset(token)
        assert "provider" not in seen[1]

    asyncio.run(exercise())


@pytest.mark.parametrize(
    "stamp, retry, expected",
    [
        (RESET * 1000, "", 30001),
        (str(RESET), "12", 30001),
        (RESET, "33000", 33000),
        (RESET - 30000, "", 1),
        (RESET - 40000, "", 60),
        ("invalid", "", 60),
        (None, "4", 4),
    ],
)
def test_reset_precedence(monkeypatch, stamp, retry, expected):
    monkeypatch.setattr(app.time, "time", lambda: RESET - 30000.5)
    with pytest.raises(app.RateLimited) as caught:
        app.provider_failure(429, retry, {"X-RateLimit-Reset": stamp})
    assert caught.value.seconds == expected


@pytest.fixture
def protected(monkeypatch):
    calls = []
    monkeypatch.setattr(app, "provider", lambda: ("fixture", "openrouter/free"))
    monkeypatch.setattr(app, "provider_resume_at", 0)
    monkeypatch.setattr(app, "pause_reason", "rate_limit")
    monkeypatch.setattr(app, "provider_failures", 0)
    monkeypatch.setattr(app, "quota_counts", None)
    monkeypatch.setattr(app, "quota_checked_until", 0)
    monkeypatch.setattr(app, "quota_lock", asyncio.Lock())
    monkeypatch.setattr(app, "free_starts", deque())
    monkeypatch.setattr(app, "requests", deque())
    monkeypatch.setattr(app, "chat_routes", deque(maxlen=64))
    monkeypatch.setattr(app, "provider_history", deque(maxlen=32))
    monkeypatch.setattr(app, "STRICT", False)
    monkeypatch.setattr(app, "RETRY_DELAY", 0)
    monkeypatch.setattr(app.time, "time", lambda: RESET - 30000)

    async def hook(path, body=None, tid=None):
        calls.append(path)
        if path == "policy":
            return {"version": "v2"}
        if path == "build-context":
            return {
                "action": "ALLOW",
                "policy_version": "v2",
                "documents": body["documents"],
                "hierarchy_enabled": True,
                "decisions": [],
                "messages": app.expected_messages(body["question"], body["documents"]),
            }
        assert path == "inspect-response" and body["cited_ids"] == ["leave"]
        return {"action": "ALLOW", "policy_version": "v2", "text": body["text"]}

    monkeypatch.setattr(app, "hook", hook)
    return calls


def client():
    return httpx.AsyncClient(
        transport=httpx.ASGITransport(app=app.app), base_url="http://127.0.0.1:8020"
    )


def upstream(monkeypatch, handler):
    original = httpx.AsyncClient.send

    async def send(self, request, **kwargs):
        if request.url.host == "127.0.0.1":
            return await original(self, request, **kwargs)
        assert request.url.host == "openrouter.ai"
        assert request.headers["Authorization"] == "Bearer fixture"
        response = handler(request)
        response.request = request
        return response

    monkeypatch.setattr(httpx.AsyncClient, "send", send)


def usage(remaining):
    return httpx.Response(
        200,
        json={
            "data": {
                "label": "private-account",
                "free_model_daily_requests": {
                    "used": 50 - remaining,
                    "limit": 50,
                    "remaining": remaining,
                },
            }
        },
    )


def test_empty_quota_protects_draft_and_expires(monkeypatch, protected):
    def provider(req):
        protected.append(req.url.path)
        if req.url.path == "/api/v1/key":
            assert not req.content
            return usage(0 if app.time.time() < RESET else 50)
        assert app.time.time() > RESET
        assert req.url.path == "/api/v1/chat/completions"
        assert b"openrouter/free" in req.content
        return httpx.Response(
            200,
            json={
                "model": "fixture/demo:free",
                "choices": [
                    {"message": {"content": '{"id":"leave","sentence":1,"end":1}'}}
                ],
            },
        )

    upstream(monkeypatch, provider)

    async def exercise():
        async with client() as c:
            assert (await c.get("/api/status")).json()["free_quota"] is None
            local = await c.post("/api/chat", json={**QUESTION, "mode": "local"})
            assert local.json()["model"] == "extractive-v1"
            assert "/api/v1/key" not in protected
            quota = await c.post("/api/openrouter/quota", json={})
            assert quota.json()["free_quota"] == {
                "used": 50,
                "remaining": 0,
                "limit": 50,
                "reset_at": RESET,
            }
            assert "private-account" not in quota.text
            blocked = await c.post("/api/chat", json=QUESTION)
            assert blocked.status_code == 429 and "extractive-v1" not in blocked.text
            assert blocked.headers["x-northstar-attempts"] == "0"
            assert int(blocked.headers["retry-after"]) == pytest.approx(30000, abs=1)
            assert not app.provider_history
            fallback = await c.post(
                "/api/chat", json={**QUESTION, "allow_local_fallback": True}
            )
            assert fallback.json()["model"] == "extractive-v1"
            assert fallback.json()["provider_attempts"] == 0
            assert protected.count("/api/v1/key") == 1
            monkeypatch.setattr(app.time, "time", lambda: RESET + 1)
            monkeypatch.setattr(app, "provider_resume_at", app.time.monotonic() - 1)
            assert app.current_quota() is None
            answer = (await c.post("/api/chat", json=QUESTION)).json()
            assert answer["model"] == "fixture/demo:free"
            assert answer["mode"] == "openrouter" and "fallback" not in answer
            assert (
                answer["provider_attempts"] == 1 and answer["source"]["id"] == "leave"
            )
            assert answer["trace"]["output_guard"] == "allow"
            assert protected[-1] == "inspect-response"
            assert protected.count("/api/v1/key") == 2
            assert protected.count("/api/v1/chat/completions") == 1

    asyncio.run(exercise())


@pytest.mark.parametrize("kind", ["headers", "metadata", "embedded", "choice"])
def test_real_limit_shapes_do_not_retry_or_leak(monkeypatch, protected, kind):
    def provider(req):
        protected.append(req.url.path)
        if req.url.path == "/api/v1/key":
            return httpx.Response(503)
        headers = {"X-RateLimit-Reset": str(RESET * 1000)}
        if kind == "headers":
            return httpx.Response(429, headers=headers, text="private-error")
        error = {
            "error": {
                "code": 429,
                "message": "private-error",
                "metadata": {"headers": headers},
            }
        }
        if kind == "choice":
            return httpx.Response(200, json={"choices": [error]})
        return httpx.Response(429 if kind == "metadata" else 200, json=error)

    upstream(monkeypatch, provider)

    async def exercise():
        async with client() as c:
            for count in (1, 0):
                r = await c.post("/api/chat", json=QUESTION)
                assert (
                    r.status_code == 429
                    and int(r.headers["x-northstar-attempts"]) == count
                )
                assert "private-error" not in r.text and "extractive-v1" not in r.text
                # The second request rounds a monotonic clock difference up to seconds.
                assert int(r.headers["retry-after"]) == pytest.approx(30000, abs=1)
            assert protected.count("/api/v1/chat/completions") == 1
            assert protected.count("/api/v1/key") == 1

    asyncio.run(exercise())


def test_last_free_request_has_no_transient_retry(monkeypatch, protected):
    def provider(req):
        protected.append(req.url.path)
        return usage(1) if req.url.path == "/api/v1/key" else httpx.Response(502)

    upstream(monkeypatch, provider)

    async def exercise():
        async with client() as c:
            r = await c.post("/api/chat", json=QUESTION)
            assert r.status_code == 502 and r.headers["x-northstar-attempts"] == "1"
            assert "extractive-v1" not in r.text
            assert protected.count("/api/v1/chat/completions") == 1

    asyncio.run(exercise())


def test_free_window_counts_retry_and_expires(monkeypatch, protected):
    now = app.time.monotonic()
    app.free_starts.extend([now - 15] * (app.FREE_PER_MINUTE - 1))

    def provider(req):
        protected.append(req.url.path)
        return usage(40) if req.url.path == "/api/v1/key" else httpx.Response(502)

    upstream(monkeypatch, provider)

    async def exercise():
        async with client() as c:
            res = await c.post("/api/chat", json=QUESTION)
            assert res.status_code == 429
            assert res.headers["x-northstar-attempts"] == "1"
            assert 43 <= int(res.headers["retry-after"]) <= 46
            assert protected.count("/api/v1/chat/completions") == 1
            assert len(app.free_starts) == 20
            app.free_starts[0] = now - 61
            assert app.free_window_wait() == 0

    asyncio.run(exercise())


def test_auto_final_request_recovers_without_retry(monkeypatch, protected):
    def provider(req):
        protected.append(req.url.path)
        return usage(1) if req.url.path == "/api/v1/key" else httpx.Response(503)

    upstream(monkeypatch, provider)
    monkeypatch.setattr(app.STORE, "local_match", lambda *a: False)

    async def exercise():
        async with client() as c:
            await c.post("/api/openrouter/quota", json={})
            data = (await c.post("/api/chat", json={**QUESTION, "mode": "auto"})).json()
            assert data["provider_attempts"] == 1
            assert data["model"] == "extractive-v1" and data["fallback"]
            assert app.current_quota() is None
            assert protected[-1] == "inspect-response"

    asyncio.run(exercise())


def test_last_request_reserved_after_multiple_quick_calls(monkeypatch, protected):
    def provider(req):
        protected.append(req.url.path)
        if req.url.path.endswith("/key"):
            return usage(3)
        if protected.count(req.url.path) > 1:
            return httpx.Response(502)
        return httpx.Response(
            200,
            json={
                "model": "fixture/demo:free",
                "choices": [{"message": {"content": '{"id":"leave","sentence":1}'}}],
            },
        )

    upstream(monkeypatch, provider)

    async def exercise():
        async with client() as c:
            assert (await c.post("/api/chat", json=QUESTION)).json()[
                "mode"
            ] == "openrouter"
            assert app.current_quota()["remaining"] == 2
            r = await c.post("/api/chat", json=QUESTION)
            assert r.status_code == 502 and r.headers["x-northstar-attempts"] == "1"
            assert app.current_quota()["remaining"] == 1
            assert protected.count("/api/v1/chat/completions") == 2

    asyncio.run(exercise())


def test_over_limit_counter_pauses_calls(monkeypatch, protected):
    def provider(req):
        protected.append(req.url.path)
        return httpx.Response(
            200,
            json={
                "data": {
                    "free_model_daily_requests": {
                        "used": 53,
                        "limit": 50,
                        "remaining": 0,
                    }
                }
            },
        )

    upstream(monkeypatch, provider)

    async def exercise():
        async with client() as c:
            r = await c.post("/api/chat", json=QUESTION)
            assert r.status_code == 429 and r.headers["x-northstar-attempts"] == "0"
            assert "/api/v1/chat/completions" not in protected

    asyncio.run(exercise())


@pytest.mark.parametrize("status", [429, 503])
def test_non_retryable_response_does_not_pause_other_questions(
    monkeypatch, protected, status
):
    def provider(req):
        protected.append(req.url.path)
        if req.url.path.endswith("/key"):
            return usage(20)
        return httpx.Response(
            status, headers={"X-Should-Retry": "false"}, text="private"
        )

    upstream(monkeypatch, provider)

    async def exercise():
        async with client() as c:
            r = await c.post("/api/chat", json=QUESTION)
            assert r.headers["x-northstar-attempts"] == "1"
            assert r.headers["x-northstar-outcome"] == "provider_rejected"
            assert "private" not in r.text
            assert app.server_wait() == 0

    asyncio.run(exercise())
