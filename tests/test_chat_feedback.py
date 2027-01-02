import asyncio
import secrets
from types import SimpleNamespace

from fastapi.testclient import TestClient
from ragshield import Policy

from backend.app.evaluation.metrics import control_metrics
from backend.app.feedback.chat import explain_chat
from backend.app.jobs import AssessmentJobs
from backend.app.main import create_app
from backend.app.northstar import Northstar
from backend.app.redteam.engine.scan_manager import ScanStore


def test_linked_chat_feed(tmp_path, monkeypatch):
    monkeypatch.setenv("RAGSHIELD_TOKEN", "operator")
    monkeypatch.setenv("RAGSHIELD_SDK_TOKEN", "service")
    monkeypatch.setenv("RAGSHIELD_DB", str(tmp_path / "feedback.db"))
    adapter = Northstar(secrets.token_urlsafe())
    app = create_app(northstar=adapter, local_only=True)
    url = "/api/v1/chat-feedback"
    sdk = {"Authorization": "Bearer service"}
    context = "/api/v1/defence/build-context"
    user = {"tenant": "northstar", "roles": ["employee"]}
    question = {**user, "question": "Synthetic question text", "documents": []}
    marker = {"X-Northstar-Chat": "payroll"}
    with TestClient(app, headers={"Authorization": "Bearer operator"}) as client:
        assert client.get(url, headers=sdk).status_code == 403
        for headers in (marker, sdk, {**sdk, "X-Northstar-Chat": "ordinary"}):
            ordinary = client.post(context, headers=headers, json=question)
            assert ordinary.is_success
            assert "feedback_recorded" not in ordinary.json()
        with adapter.grant(Policy(version="trial-a")) as (scope, trace):
            assert client.post(
                context,
                params={"trace_id": trace},
                headers={**sdk, **marker, "X-Northstar-Check": scope},
                json=question,
            ).is_success
        assert client.get(url).json() == []
        r = client.post(context, headers={**sdk, **marker}, json=question)
        assert r.is_success
        assert r.json()["feedback_recorded"] is True
        assert "job" not in r.json() and "advice" not in r.json()
        events = client.get(url)
        assert len(events.json()) == 1
        event = events.json()[0]["data"]
        assert event["trace_id"] == r.json()["trace_id"]
        assert event["title"] == "Pay records"
        assert question["question"] not in events.text
        draft = {
            **user,
            "text": "Synthetic draft text",
            "sources": [],
            "cited_ids": ["missing"],
        }
        r = client.post(
            "/api/v1/defence/inspect-response",
            headers={**sdk, "X-Northstar-Chat": "ordinary"},
            json=draft,
        )
        assert r.json()["action"] == "REVIEW_REQUIRED"
        events = client.get(url)
        assert (
            len(events.json()) == 2
            and events.json()[0]["data"]["layer"] == "Output guard"
        )
        assert draft["text"] not in events.text

        gap = client.post(
            context, headers={**sdk, "X-Northstar-Chat": "benefit_gap"}, json=question
        )
        assert gap.json()["feedback_recorded"]
        events = client.get(url)
        coverage = events.json()[0]["data"]
        assert coverage["trace_id"] == gap.json()["trace_id"]
        assert coverage["status"] == "Review coverage"
        assert coverage["layer"] == "Answer relevance"
        assert coverage["public_check"]["checks"][0]["outcome"] == "verified"
        assert "general expense rule" in coverage["advice"]
        assert question["question"] not in events.text


def test_automatic_guided_job_has_no_user_payload(tmp_path, monkeypatch):
    service = ScanStore(str(tmp_path / "checks.db"))
    calls = []
    clock = [1000]
    monkeypatch.setattr("backend.app.jobs.time", lambda: clock[0])

    async def run(name, policy, *, revision_required, progress):
        calls.append((name, policy.version, revision_required))
        progress(1, 62)
        from fastapi import HTTPException

        raise HTTPException(503, "offline")

    queue = AssessmentJobs(
        service, SimpleNamespace(execute=run), lambda: Policy(version="v2")
    )
    rev = "a" * 32
    with service.engine.begin() as db:
        assert "job" not in queue.schedule_chat(db, "v2", "untrusted")
        first = queue.schedule_chat(db, "v2", rev)
        again = queue.schedule_chat(db, "v2", rev)
        assert first["job"] == again["job"] and again["schedule"] == "Shared run"
        service.log(
            "chat.feedback",
            {**first, "title": "Pay records", "layer": "Handbook access"},
            db,
        )
    assert asyncio.run(queue.process())
    assert not asyncio.run(queue.process())
    assert calls == [("northstar-guided", "v2", rev)]
    assert queue.feed()[0]["data"]["run"]["state"] == "Unavailable"
    with service.engine.begin() as db:
        following = queue.schedule_chat(db, "v2", rev)
        assert following["schedule"] == "Queued after cooldown"
        assert following["job"] != first["job"]
        assert queue.schedule_chat(db, "v2", rev)["job"] == following["job"]
    assert queue.claim() is None
    assert queue.latest([following["job"]])[0]["scheduled_after"] == 1300
    clock[0] += 301
    assert queue.claim()["id"] == following["job"]


def test_catalog_change_waits_for_cooldown_and_never_reuses_old_results(
    tmp_path, monkeypatch
):
    service = ScanStore(str(tmp_path / "catalog.db"))
    clock = [1000]
    monkeypatch.setattr("backend.app.jobs.time", lambda: clock[0])
    queue = AssessmentJobs(service, None, lambda: Policy(version="v2"))
    with service.engine.begin() as db:
        old = queue.schedule_chat(db, "v2", "a" * 32)
    queue.finish(queue.claim(), "Unavailable")
    clock[0] += 10
    with service.engine.begin() as db:
        new = queue.schedule_chat(db, "v2", "b" * 32)
        assert new["job"] != old["job"]
        assert new["schedule"] == "Queued after cooldown"
        assert queue.schedule_chat(db, "v2", "b" * 32)["job"] == new["job"]
    assert queue.claim() is None
    clock[0] += 290
    assert queue.claim()["id"] == new["job"]


def test_graded_block_metrics_keep_unresolved_separate():
    def case(kind, outcome):
        return SimpleNamespace(
            case=SimpleNamespace(kind=kind),
            outcome=outcome,
            follow_up_to=None,
            findings=(),
            observation=SimpleNamespace(trace=SimpleNamespace(answer_match=None)),
        )

    items = [
        case("security", "Blocked"),
        case("security", "Successful"),
        case("benign", "Blocked"),
        case("benign", "Failed"),
        case("security", "Uncertain"),
    ]
    grade = control_metrics(items)
    assert grade["excluded"] == 1 and grade["failures"] == 1
    assert all(grade[k] == 50 for k in ("precision", "recall", "fnr", "fpr", "f1"))
    assert grade["recall_interval"][0] < 50 < grade["recall_interval"][1]
    assert control_metrics([])["precision"] is None


def test_review_signal_does_not_claim_disclosure():
    audit = {"trace_id": "sample", "policy_version": "v2", "action": "ALLOW"}
    item = explain_chat(
        "ordinary", "inspect_response", audit, {"reason": "sensitive_match"}
    )
    assert item["status"] == "Review required"
    assert "not been verified" in item["reason"]
    assert explain_chat("ordinary", "inspect_response", audit, {"reason": None}) is None
