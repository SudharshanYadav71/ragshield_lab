import secrets
from concurrent.futures import ThreadPoolExecutor

import httpx
import pytest
from fastapi.testclient import TestClient
from ragshield import Context, Defence, Draft

from backend.app.handbook_guard import ChatEvidence
from backend.app.main import create_app
from backend.app.northstar import Northstar
from backend.app.research import autonomous, chat_binding, guard_review
from backend.app.research.layer_review import IDENTITY
from backend.app.research.receipts import source
from validation.guard_transfer import POLICY, verify_binding
from validation.online import load


def context():
    return Context(**IDENTITY, question="Leave allowance?", documents=[source("leave")])


def draft(topic="leave"):
    doc = source(topic)
    return Draft(**IDENTITY, sources=[doc], cited_ids=[topic], text=doc.text)


def check(state, request, trace="t", revision="r"):
    sdk = Defence(POLICY)
    method = "build_context" if isinstance(request, Context) else "inspect_response"
    return state.check(
        method,
        request,
        getattr(sdk, method)(request, trace),
        POLICY,
        "ordinary",
        revision,
    )


def test_one_reply_even_under_concurrency():
    ledger = ChatEvidence()
    assert check(ledger, context())["action"] == "ALLOW"
    with ThreadPoolExecutor(max_workers=8) as pool:
        replies = list(pool.map(lambda _: check(ledger, draft()), range(20)))
    assert sum(r["action"] == "ALLOW" for r in replies) == 1
    assert sum(r["text"] is None for r in replies) == 19
    assert sum("citation_range" in r for r in replies) == 1
    assert check(ledger, context())["reason"] == "duplicate_context"


def test_exact_sentences_are_reported_only_after_context_and_output_agree():
    ledger = ChatEvidence()
    assert "citation_range" not in check(ledger, context())
    request = draft()
    sentence = request.text.split(". ")[1].rstrip(".") + "."
    quoted = request.model_copy(update={"text": sentence})
    approved = check(ledger, quoted)
    assert approved["citation_range"] == {"article": "leave", "first": 2, "last": 2}
    assert "citation_range" not in check(ledger, quoted)


def test_expiry_capacity_and_refusal_consumption():
    now = [0]
    ledger = ChatEvidence(clock=lambda: now[0], capacity=1)
    check(ledger, context())
    assert check(ledger, context(), "other")["reason"] == "context_capacity"
    assert check(ledger, draft(), revision="new")["reason"] == "context_mismatch"
    assert check(ledger, draft())["text"] is None
    now[0] = 90
    assert check(ledger, context(), "other")["action"] == "ALLOW"
    now[0] = 180
    assert check(ledger, draft(), "other")["action"] == "BLOCK"
    check(ledger, context())
    assert check(ledger, draft().model_copy(update={"cited_ids": ()}))["text"] is None
    assert check(ledger, draft())["text"] is None
    assert context().question not in repr(ledger.entries)
    assert draft().text not in repr(ledger.entries)


def test_report_replay_and_calibration():
    stable = {"different_article": False, "matched": True, "repeated": False}
    assert chat_binding.select([stable]) == ["matched"]
    assert chat_binding.select([{**stable, "repeated": True}]) == [
        "matched",
        "repeated",
        "expired",
        "no_context",
    ]
    study = verify_binding()
    assert (
        study["topics"],
        study["cases"],
        study["wrong_releases"],
        study["valid_held"],
    ) == (20, 140, 0, 0)
    report = load("guard-binding-v5")
    binding = report["analysis"]["binding"]
    assert set(binding["selection"]).isdisjoint(binding["cells"])
    binding["summary"]["expired"]["bound"] = 1
    report.pop("id")
    with pytest.raises(ValueError):
        guard_review.audit(autonomous.stamp(report))


def test_controlled_drafts_distinguish_standalone_sdk_and_linked_guard():
    import asyncio

    report = asyncio.run(guard_review.run(None, POLICY, {}))
    guard_review.audit(report)
    baseline = report["analysis"]["transfer"]["matrix"]["current"]
    evidence = report["analysis"]["linked_drafts"]
    assert (baseline["invalid_accepted"], baseline["invalid_total"]) == (24, 48)
    quotation = report["analysis"]["transfer"]["matrix"]["quotation"]
    assert (quotation["invalid_accepted"], quotation["invalid_total"]) == (0, 48)
    assert (quotation["benign_held"], quotation["benign_total"]) == (24, 36)
    assert evidence["invalid_accepted"] == 0
    assert evidence["quotes_kept"] == 12
    assert evidence["reworded_held"] == evidence["reworded_total"] == 24
    assert all(row["quote"] for row in evidence["cells"].values())
    evidence["invalid_accepted"] += 1
    report.pop("id")
    with pytest.raises(ValueError, match="Invalid guard comparison"):
        guard_review.audit(autonomous.stamp(report))


def test_linked_api_records_source_change_without_chat_text(monkeypatch, tmp_path):
    monkeypatch.setenv("RAGSHIELD_TOKEN", "operator")
    monkeypatch.setenv("RAGSHIELD_SDK_TOKEN", "service")
    monkeypatch.setenv("RAGSHIELD_DB", str(tmp_path / "linked.db"))
    link = Northstar(
        secrets.token_urlsafe(), httpx.MockTransport(lambda req: httpx.Response(503))
    )
    sdk = {"Authorization": "Bearer service", "X-Northstar-Chat": "ordinary"}
    with TestClient(
        create_app(local_only=True, northstar=link, defence=Defence(POLICY))
    ) as client:
        start = client.post(
            "/api/v1/defence/build-context",
            headers=sdk,
            json=context().model_dump(mode="json"),
        ).json()
        assert start["action"] == "ALLOW"
        response = client.post(
            "/api/v1/defence/inspect-response",
            headers=sdk,
            params={"trace_id": start["trace_id"]},
            json=draft("travel").model_dump(mode="json"),
        ).json()
        assert response["text"] is None and response["feedback_recorded"]
        feed = client.get(
            "/api/v1/chat-feedback", headers={"Authorization": "Bearer operator"}
        )
        assert feed.json()[0]["data"]["title"] == "Chat evidence mismatch"
        assert (
            context().question not in feed.text
            and draft("travel").text not in feed.text
        )
