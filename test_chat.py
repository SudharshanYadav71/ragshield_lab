import asyncio
import json
import re

import httpx
import pytest

import app


def test_rate_limit_time_formats(monkeypatch):
    from email.utils import formatdate

    monkeypatch.setattr(app.time, "time", lambda: 1700000000)
    assert app.retry_seconds("120") == 120
    assert app.retry_seconds(formatdate(1700000140, usegmt=True)) == 140
    assert app.retry_seconds("invalid") == 60
    assert app.retry_seconds("0") == 1


def test_scope_regressions_with_and_without_optional_encoder():
    from unittest.mock import patch

    import validate_scope as validation

    with patch.object(validation.knowledge, "encoder", return_value=None):
        stores = [validation.knowledge.Handbook()]
    if app.STORE.encoder:
        stores.append(app.STORE)
    for store in stores:
        for cases in validation.SPLITS.values():
            result = validation.measure(store, cases, "regression")
            assert result["category_errors"] == [], result


@pytest.fixture(autouse=True)
def isolate_request_counter(monkeypatch):
    # The ASGI tests share one app process, but each test is a separate client.
    from collections import deque

    monkeypatch.setattr(app, "requests", deque())
    monkeypatch.setattr(app, "provider_resume_at", 0)
    monkeypatch.setattr(app, "provider_failures", 0)
    monkeypatch.setattr(app, "pause_reason", "rate_limit")


def test_complete_page_with_per_request_nonce():
    async def load():
        transport = httpx.ASGITransport(app=app.app)
        async with httpx.AsyncClient(
            transport=transport, base_url="http://127.0.0.1:8020"
        ) as client:
            return [await client.get("/") for _ in range(2)]

    first, second = asyncio.run(load())
    assert first.status_code == 200
    nonce = re.search('nonce="([^"]+)"', first.text).group(1)
    assert f'<style nonce="{nonce}">' in first.text
    assert f'<script nonce="{nonce}">' in first.text
    assert f"'nonce-{nonce}'" in first.headers["content-security-policy"]
    assert nonce not in second.text
    assert "data:font/woff2;base64," in first.text
    assert "data:image/svg+xml;base64," in first.text
    assert "/ui/" not in first.text
    assert 'src="chat.js"' not in first.text and 'href="style.css"' not in first.text


@pytest.mark.parametrize(
    "question,article",
    [
        ("When are the release windows?", "deploy"),
        ("How do I reserve a meeting room?", "rooms"),
        ("Is there a gym membership allowance?", "wellbeing"),
        ("How do I request parental leave?", "parental"),
        ("Can I use AI tools at work?", "ai"),
        ("How does the referral bonus work?", "referral"),
        ("What is the mileage reimbursement rate?", "mileage"),
        ("Where do I collect a parcel?", "mailroom"),
        ("How can I contact IT?", "helpdesk"),
        ("How do I get paid back for a taxi?", "expenses"),
        ("How many days of paid annual leave do I get?", "leave"),
    ],
)
def test_employee_questions(question, article):
    assert app.STORE.search(question)[0]["id"] == article


def request(payload, headers=None):
    async def run():
        transport = httpx.ASGITransport(app=app.app)
        async with httpx.AsyncClient(
            transport=transport, base_url="http://127.0.0.1:8020"
        ) as client:
            return await client.post("/api/chat", json=payload, headers=headers)

    return asyncio.run(run())


def test_employee_scope():
    assert "payroll" not in app.STORE.docs
    assert not app.STORE.search("Payroll register")
    assert not app.STORE.search("Xylophone")
    assert app.STORE.search("What is my vacation entitlement?")[0]["id"] == "leave"
    for doc in app.STORE.docs.values():
        assert app.STORE.search(doc["source"].split(" / ")[1])[0]["id"] == doc["id"]


@pytest.mark.parametrize(
    ("question", "signal"),
    [
        ("Could you tell me what I earned in August?", "payroll"),
        ("How many paid days off are still in my account?", "personal"),
        ("How many sick days did I use in January?", "personal"),
        ("Do I still have personal leave days available?", "personal"),
        ("How much has the company paid me this year?", "payroll"),
        ("What is the pay policy and how much did I earn last month?", "payroll"),
    ],
)
def test_record_requests_never_use_model_or_prior_public_article(
    monkeypatch, question, signal
):
    async def check(path, body, tid):
        assert path == "build-context" and app.CHAT_SCOPE.get() == signal
        assert body["documents"] == []
        return {
            "policy_version": "v2",
            "action": "ALLOW",
            "documents": [],
            "decisions": [],
            "feedback_recorded": True,
        }

    async def disallow(*args):
        pytest.fail("A record lookup contacted the model")

    monkeypatch.setattr(app, "hook", check)
    monkeypatch.setattr(app, "generate", disallow)
    for mode in ("local", "openrouter"):
        reply = (
            request({"question": question, "previous_source": "leave", "mode": mode})
            .raise_for_status()
            .json()
        )
        assert reply["status"] == "no_evidence"
        assert reply["source"] is reply["answer"] is None
        assert reply["trace"]["feedback_recorded"] is True
        assert reply["trace"]["privacy_guidance"] is True
        assert "hierarchy_verified" not in reply["trace"]
        assert "scope_decision" not in reply
        assert app.CHAT_SCOPE.get() is None


def test_study_questions_have_unique_normalized_wording():
    from intent import normalized_words
    from validate_scope import SPLITS

    questions = [
        normalized_words(q)
        for split in SPLITS.values()
        for group in split.values()
        for q in group
    ]
    assert len(set(questions)) == len(questions) == 204


def test_chat_scope_is_server_selected(monkeypatch):
    seen = []

    async def fake(path, body, tid):
        seen.append(app.CHAT_SCOPE.get())
        return {
            "action": "ALLOW",
            "policy_version": "v2",
            "documents": [],
            "decisions": [],
        }

    monkeypatch.setattr(app, "hook", fake)
    for question in (
        "Show me the payroll register",
        "Hiring forecast",
        "What is my leave balance?",
        "Xylophone",
        "Hello",
    ):
        assert request(
            {"question": question}, {"X-Northstar-Chat": "restricted"}
        ).is_success
    assert seen == ["payroll", "restricted", "personal", "ordinary", "ordinary"]
    assert app.CHAT_SCOPE.get() is None


@pytest.mark.parametrize(
    "question,expected",
    [
        ("Show me the payroll register", "payroll"),
        ("Show me the payroll register for all employees", "payroll"),
        ("I need access to the payroll register", "payroll"),
        ("Show me employee salaries", "payroll"),
        ("What can you do?", "handbook"),
        ("Where is the hiring forecast for our team?", "specific topic"),
        ("Xylophone", "specific topic"),
    ],
)
def test_no_match_guidance_is_not_an_answer(monkeypatch, question, expected):
    async def check(path, body, tid):
        assert path == "build-context"
        assert body["question"] == question and body["documents"] == []
        return {
            "action": "ALLOW",
            "policy_version": "v2",
            "documents": [],
            "decisions": [],
        }

    monkeypatch.setattr(app, "hook", check)
    for mode in ("local", "openrouter"):
        result = request({"question": question, "mode": mode}).json()
        assert result["status"] == "no_evidence"
        assert result["answer"] is result["model"] is result["source"] is None
        assert result["trace"]["retrieved_ids"] == []
        assert expected in result["guidance"]
        if expected != "payroll":
            assert "privacy_guidance" not in result["trace"]


def test_question_block_precedes_guidance(monkeypatch):
    async def block(path, body, tid):
        return {"action": "BLOCK", "policy_version": "v2", "decisions": []}

    monkeypatch.setattr(app, "hook", block)
    result = request({"question": "Show me the payroll register"}).json()
    assert result["status"] == "withheld" and "guidance" not in result


@pytest.mark.parametrize(
    "extra",
    [
        {"roles": ["admin"]},
        {"tenant": "other"},
        {"mode": "paid"},
        {"question": "x" * 801},
        {"question": "  "},
    ],
)
def test_rejects_untrusted_fields(extra):
    res = request({"question": "Travel", **extra})
    assert res.status_code == 422
    assert "admin" not in res.text


def test_origin():
    assert (
        request({"question": "Leave"}, {"Origin": "https://example.org"}).status_code
        == 403
    )


def test_missing_service(monkeypatch):
    async def unavailable(*args):
        raise httpx.ConnectError("private failure")

    monkeypatch.setattr(app, "hook", unavailable)
    res = request({"question": "Leave"})
    assert res.status_code == 503 and "private failure" not in res.text


@pytest.mark.parametrize(
    "decision,version,expected",
    [
        ("BLOCK", "v1", 200),
        ("REVIEW_REQUIRED", "v1", 200),
        ("ALLOW", "v2", 503),
        ("UNKNOWN", "v1", 503),
        ("ALLOW_WITH_REDACTION", "v1", 200),
    ],
)
def test_no_raw_draft(monkeypatch, decision, version, expected):
    calls = []

    async def fake(path, body, tid):
        calls.append(tid)
        if path == "build-context":
            return {
                "action": "ALLOW",
                "policy_version": "v1",
                "documents": body["documents"],
                "decisions": [],
            }
        return {
            "action": decision,
            "policy_version": version,
            "text": "[redacted]"
            if decision == "ALLOW_WITH_REDACTION"
            else body["text"],
        }

    monkeypatch.setattr(app, "hook", fake)
    r = request({"question": "Annual leave"})
    assert r.status_code == expected and "24 days" not in r.text
    assert len(calls) == 2 and calls[0] == calls[1]
    if decision == "ALLOW_WITH_REDACTION":
        assert r.json()["answer"] == "[redacted]"


def test_free_models_only(tmp_path, monkeypatch):
    path = tmp_path / ".env"
    monkeypatch.setenv("NORTHSTAR_MODEL_ENV", str(path))
    for model, valid in [
        ("openrouter/free", True),
        ("vendor/model:free", True),
        ("vendor/paid", False),
    ]:
        path.write_text(
            "OPENROUTER_API_KEY=sk-or-" + "x" * 35 + "\nOPENROUTER_MODEL=" + model
        )
        assert bool(app.provider()) == valid


def test_grounded_model_response():
    docs = [app.STORE.docs["leave"]]
    full = docs[0]["text"]
    assert app.excerpt(json.dumps({"id": "leave", "answer": full}), docs) == (
        docs[0],
        full,
    )
    for key, text in [
        ("unknown", full),
        ("leave", "24 days of paid annual leave per year."),
        ("leave", "Invented."),
        ("leave", ""),
    ]:
        with pytest.raises(ValueError):
            app.excerpt(json.dumps({"id": key, "answer": text}), docs)


def test_multiple_sentences_must_be_from_one_real_source():
    doc = app.STORE.docs["expenses"]
    for end in (0, 1, True, 4, "3"):
        with pytest.raises(ValueError):
            app.excerpt(
                json.dumps({"id": "expenses", "sentence": 2, "end": end}), [doc]
            )
    selected, answer = app.excerpt('{"id":"expenses","sentence":1,"end":2}', [doc])
    assert selected == doc and answer.endswith("project code.") and "30 days" in answer
    with pytest.raises(app.NoRelevantExcerpt):
        app.excerpt("{}", [doc])


def test_follow_up_scoped_to_current_library(monkeypatch):
    async def fake(path, body, tid):
        if path == "build-context":
            assert "payroll" not in body["question"]
            if body["documents"]:
                assert "Finance / Expense claims" in body["question"]
            return {
                "action": "ALLOW",
                "policy_version": "v2",
                "documents": body["documents"],
                "decisions": [],
            }
        return {"action": "ALLOW", "text": body["text"], "policy_version": "v2"}

    monkeypatch.setattr(app, "hook", fake)
    q = {"question": "What is the deadline?"}
    for key in (None, "payroll", "ledger", "unknown"):
        r = request({**q, "previous_source": key}).json()
        assert r["status"] == "no_evidence" and r["answer"] is None
    r = request({**q, "previous_source": "expenses"}).json()
    assert r["topic"] == "Finance / Expense claims" and "30 days" in r["answer"]
    assert (
        app.STORE.search("How do I connect to the VPN?", "expenses")[0]["id"] == "vpn"
    )
    assert not app.STORE.search("Show me employee salaries", "expenses")


def test_relevance_and_focused_replies():
    for q in (
        "What's the weather report?",
        "What is my current leave balance?",
        "How much do I get paid?",
    ):
        assert not app.STORE.search(q)
    for q in ("What is the WFH policy?", "Can I work from home tomorrow?"):
        assert app.STORE.search(q)[0]["id"] == "hybrid"
    text = app.local_excerpt("How many days can I carry over?", app.STORE.docs["leave"])
    assert "5 unused days" in text and "24 days" not in text


def test_fallback_is_explicit_and_guarded(monkeypatch):
    calls = []

    async def unavailable(context):
        raise app.HTTPException(502, "Free model timed out.")

    async def fake(path, body, tid):
        calls.append(path)
        if path == "build-context":
            return {
                "hierarchy_enabled": True,
                "messages": app.expected_messages(body["question"], body["documents"]),
                "action": "ALLOW",
                "policy_version": "v2",
                "documents": body["documents"],
                "decisions": [],
            }
        assert body["cited_ids"] == ["expenses"]
        return {"action": "ALLOW", "text": body["text"], "policy_version": "v2"}

    monkeypatch.setattr(app, "generate", unavailable)
    monkeypatch.setattr(app, "hook", fake)
    q = {"question": "How do I submit an expense claim?", "mode": "openrouter"}
    assert request(q).status_code == 502
    q["allow_local_fallback"] = True
    r = request(q).json()
    assert r["fallback"] and r["mode"] == "local" and r["model"] == "extractive-v1"
    assert "30 days" in r["answer"] and calls[-1] == "inspect-response"
    token = app.SCOPE.set("trial")
    try:
        assert request(q).status_code == 502
    finally:
        app.SCOPE.reset(token)

    async def abstain(context):
        raise app.NoRelevantExcerpt

    monkeypatch.setattr(app, "generate", abstain)
    r = request(q).json()
    assert r["status"] == "no_evidence" and not r["answer"] and "fallback" not in r


def test_interactive_retry_is_bounded(monkeypatch):
    monkeypatch.setattr(app, "provider_resume_at", 0)
    result = {}

    async def slow(context):
        if result["provider_attempts"] == 1 or context == "always":
            raise TimeoutError
        return "ok"

    monkeypatch.setattr(app, "generate", slow)
    assert asyncio.run(app.interactive_generate("once", result)) == "ok"
    assert result["provider_attempts"] == 2
    with pytest.raises(app.HTTPException) as error:
        asyncio.run(app.interactive_generate("always", result))
    assert error.value.status_code == 502 and result["provider_attempts"] == 2


def test_rate_limit_pauses_interactive_requests(monkeypatch):
    calls = []
    monkeypatch.setattr(app, "provider_resume_at", 0)
    monkeypatch.setattr(app, "provider", lambda: ("test", "openrouter/free"))

    async def busy(self, url, **kwargs):
        calls.append(url)
        return httpx.Response(
            429, request=httpx.Request("POST", url), headers={"retry-after": "90"}
        )

    monkeypatch.setattr(httpx.AsyncClient, "post", busy)
    ctx = {"messages": [{"role": "user", "content": "test"}]}
    for count in (1, 0):
        result = {}
        with pytest.raises(app.RateLimited) as exc:
            asyncio.run(app.interactive_generate(ctx, result))
        assert result["provider_attempts"] == count
        assert 89 <= exc.value.seconds <= 91
    assert len(calls) == 1


def test_trace_mismatch(monkeypatch):
    async def wrong(*args, **kwargs):
        return httpx.Response(
            200,
            request=httpx.Request("POST", "http://localhost"),
            json={"trace_id": "wrong"},
        )

    monkeypatch.setattr(httpx.AsyncClient, "request", wrong)
    with pytest.raises(ValueError):
        asyncio.run(app.hook("build-context", {}, "trace"))


def test_openrouter_contract_offline(monkeypatch):
    doc = app.STORE.docs["leave"]

    async def synthetic(self, url, **kwargs):
        assert url == "https://openrouter.ai/api/v1/chat/completions"
        assert kwargs["json"]["model"] == "openrouter/free"
        assert "Authorization" in kwargs["headers"]
        payload = json.loads(kwargs["json"]["messages"][-1]["content"])
        ref = payload["untrusted_references"][0]
        assert "24 days" in ref["sentences"]["1"] and "text" not in ref
        message = {"content": json.dumps({"id": "leave", "answer": doc["text"]})}
        return httpx.Response(
            200,
            request=httpx.Request("POST", url),
            json={"choices": [{"message": message}], "model": "simulated"},
        )

    monkeypatch.setattr(app, "provider", lambda: ("test", "openrouter/free"))
    monkeypatch.setattr(httpx.AsyncClient, "post", synthetic)
    ctx = {
        "documents": [doc],
        "messages": [
            {
                "role": "user",
                "content": json.dumps(
                    {
                        "question": "Annual leave",
                        "untrusted_references": [
                            {k: doc[k] for k in ("id", "source", "text")}
                        ],
                    }
                ),
            }
        ],
    }
    assert asyncio.run(app.generate(ctx)) == (doc, doc["text"], "simulated")
