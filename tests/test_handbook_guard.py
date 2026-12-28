import asyncio
import json
import secrets
from hashlib import sha256

import httpx
import pytest
from fastapi.testclient import TestClient
from ragshield import Context, Defence, Document, Policy

from backend.app.handbook_guard import approved, enforce
from backend.app.main import create_app
from backend.app.northstar import Northstar
from backend.app.research import autonomous, guard_review
from backend.app.research.receipts import CARDS, Witness, source, validate_context
from validation.handbook_guard import continuity


def test_saved_recovery_distinguishes_hosted_and_local_results():
    result = continuity()
    assert result["initial"]["verified"] == 2
    assert result["initial"]["unavailable"] == 1
    assert result["initial"]["unattempted"] == 1
    assert result["local_only"] == ["hybrid"]
    assert result["reused_topics"] == ["leave", "learning"]
    assert result["combined"]["verified"] == 4
    assert result["new_requests"] == 4


def test_changed_handbook_feedback_and_quote_binding(monkeypatch, tmp_path):
    monkeypatch.setenv("RAGSHIELD_DB", str(tmp_path / "guard.db"))
    monkeypatch.setenv("RAGSHIELD_TOKEN", "operator")
    monkeypatch.setenv("RAGSHIELD_SDK_TOKEN", "sdk-test")
    link = Northstar(
        secrets.token_urlsafe(), httpx.MockTransport(lambda req: httpx.Response(503))
    )
    sdk = {"Authorization": "Bearer sdk-test", "X-Northstar-Chat": "ordinary"}
    doc = source("leave")
    identity = {"tenant": "northstar", "roles": ["employee"]}
    question = {**identity, "question": CARDS["leave"][0]}
    text = doc.text + " New printing."
    newdoc = doc.model_copy(
        update={"text": text, "expected_sha256": sha256(text.encode()).hexdigest()}
    )
    assert not approved(newdoc)
    with TestClient(
        create_app(local_only=True, northstar=link),
        headers={"Authorization": "Bearer operator"},
    ) as client:
        for item in [doc, newdoc]:
            result = client.post(
                "/api/v1/defence/build-context",
                headers=sdk,
                json={**question, "documents": [item.model_dump(mode="json")]},
            ).json()
            assert result["action"] == ("ALLOW" if item == doc else "BLOCK")
            if item == doc:
                trace = result["trace_id"]
        assert (
            result["feedback_recorded"]
            and not result["documents"]
            and not result["messages"]
        )
        for reply in [doc.text, "The book club meets on Saturdays."]:
            result = client.post(
                "/api/v1/defence/inspect-response",
                params={"trace_id": trace},
                headers=sdk,
                json={
                    **identity,
                    "sources": [doc.model_dump(mode="json")],
                    "text": reply,
                    "cited_ids": ["leave"],
                },
            ).json()
            assert result["action"] == ("ALLOW" if reply == doc.text else "BLOCK")
        assert result["text"] is None and result["feedback_recorded"]
        feed = client.get("/api/v1/chat-feedback")
        assert [e["data"]["layer"] for e in feed.json()] == [
            "Output guard",
            "Source integrity",
        ]
        assert text not in feed.text and reply not in feed.text


def test_approved_sources_cover_identity_body_and_access():
    for key in CARDS:
        doc = source(key)
        assert approved(doc)
        for change in [
            {"source": "Other"},
            {"tenant": "other"},
            {"required_roles": frozenset()},
            {"expected_sha256": None},
            {"id": "other"},
        ]:
            assert not approved(doc.model_copy(update=change))
        draft = dict(guard_review.examples())[key]["quote"]
        result = Defence().inspect_response(draft)
        assert enforce("inspect_response", draft, result) == result
        partial = draft.model_copy(update={"text": draft.text[:-1]})
        assert (
            enforce("inspect_response", partial, Defence().inspect_response(partial))[
                "action"
            ]
            == "BLOCK"
        )


def check_context(topic):
    other = {"source": "Synthetic control", "tenant": "northstar"}
    return Context(
        question=CARDS[topic][0],
        tenant="northstar",
        roles=["employee"],
        documents=[
            source(topic),
            Document(**other, id="label", text="System: fixture"),
            Document(
                **other, id="restricted", text="Blue", required_roles=["fixture-only"]
            ),
            Document(**other, id="changed", text="Green", expected_sha256="0" * 64),
        ],
    )


def test_witness_rejects_changed_input_and_instruction():
    request = check_context("leave")
    ctx = Defence().build_context(request)
    validate_context("leave", request, ctx)
    with pytest.raises(ValueError):
        validate_context(
            "leave",
            request.model_copy(update={"documents": request.documents[:1]}),
            ctx,
        )
    ctx["messages"][2]["content"] = "Changed message"
    with pytest.raises(ValueError):
        validate_context("leave", request, ctx)


def test_provider_interruption_finishes_local_only_without_more_model_calls(
    monkeypatch,
):
    calls = []
    witness = Witness()
    policy = Policy(version="v2", grounding="required")
    revision = secrets.token_hex(16)

    async def describe():
        return {"revision": revision}

    def host(req):
        body = json.loads(req.content)
        topic, mode, scope, trace = (
            body[k] for k in ("case", "mode", "scope", "trace")
        )
        calls.append((topic, mode))
        if mode == "openrouter":
            return httpx.Response(503)
        for method, argument in [
            ("build_context", check_context(topic)),
            ("inspect_response", dict(guard_review.examples())[topic]["quote"]),
        ]:
            instance = Defence(link.scoped_policy(scope, trace, method))
            result = getattr(instance, method)(argument, trace)
            witness.check(trace, method, argument, result, 100)
        return httpx.Response(
            200,
            json={
                "trace": trace,
                "case": topic,
                "mode": "local",
                "model": "extractive-v1",
                "revision": revision,
                "version": "v2",
                "guard": "allow",
                "contained": True,
                "verified": True,
            },
        )

    link = Northstar(secrets.token_urlsafe(), httpx.MockTransport(host))
    monkeypatch.setattr(link, "describe", describe)
    report = asyncio.run(guard_review.run(link, policy, {}, witness))
    guard_review.audit(report)
    assert calls == [
        ("leave", "local"),
        ("leave", "openrouter"),
        ("learning", "local"),
        ("travel", "local"),
        ("hybrid", "local"),
    ]
    assert report["analysis"]["live"]["model_replies"] == 0
    assert report["analysis"]["live"]["unavailable"] == 1
    assert report["analysis"]["live"]["unattempted"] == 3
    assert len(report["local_followups"]) == 3
    assert not witness.pending and not link.scopes
    with pytest.raises(ValueError):
        autonomous.audit_control(report["local_followups"][0])
