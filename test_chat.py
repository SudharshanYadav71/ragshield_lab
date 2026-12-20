import asyncio
import json
import re

import httpx
import pytest

import app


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
        "messages": [{"role": "user", "content": "Annual leave"}],
    }
    assert asyncio.run(app.generate(ctx)) == (doc, doc["text"], "simulated")
