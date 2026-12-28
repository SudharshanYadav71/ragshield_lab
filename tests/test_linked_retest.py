import asyncio
import secrets
from contextlib import asynccontextmanager
from types import SimpleNamespace

import httpx
import pytest
from fastapi.testclient import TestClient
from ragshield import Defence

from backend.app.main import create_app
from backend.app.northstar import Northstar
from backend.app.research import autonomous
from backend.app.research import linked_retest as study
from validation.linked_retest import verify
from validation.online import load


def test_retest_archive():
    result = verify()
    assert result["attempts"] == 140
    assert result["repeatable"]
    assert len(result["offline_losses"]) == 7
    for row in result["rounds"]:
        assert row["verified"]["feedback"] == {"active": 17, "trial": 17}
        assert row["verified"]["rank"] == row["verified"]["feedback"]
        assert row["verified"]["fixed"] == {"active": 15, "trial": 15}
        assert row["different_grades"] == 0
        assert row["new_holds"] == []
    report = load(study.VERSION)
    assert set(report["calibration"]["articles"]).isdisjoint(study.TOPICS)
    assert all(
        a["order"] == b["order"][::-1] for a, b in zip(*report["rounds"], strict=True)
    )


def test_post_budget_checks_do_not_change_primary_results():
    original = load(study.ORIGINAL)
    expanded = load(study.VERSION)
    study.audit(original)
    study.audit(expanded)
    assert original["revision"] == expanded["revision"]
    assert original["attempts"] == 128
    assert not {
        row[a]["trace"]
        for batch in original["rounds"]
        for row in batch
        for a in study.ARMS
    } & {
        row[a]["trace"]
        for batch in expanded["rounds"]
        for row in batch
        for a in study.ARMS
    }
    for before, after in zip(original["summaries"], expanded["summaries"], strict=True):
        assert before["results"] == after["results"]
        assert before["contrasts"] == after["contrasts"]
        diagnostic = after["diagnostic"]
        assert diagnostic["extra_calls"] == 6
        assert [step["topic"] for step in diagnostic["plan"]] == [
            "vpn",
            "visitors",
            "desks",
        ]
        assert len(after["results"]["feedback"]["plan"]) == 8


def test_diagnostic_ignores_holds_and_obeys_budget():
    history = {}
    for key, step, reason in study.schedule(history):
        if reason == "diagnostic":
            assert key not in study.TOPICS[:2]
        history[key, step] = {
            "reason": reason,
            "active": {
                "grade": "withheld" if key in study.TOPICS[:2] else "wrong_source",
                "step": step,
                "top_hit": False,
            },
        }
    assert len(history) <= study.PAIR_LIMIT
    assert sum(row["reason"] == "diagnostic" for row in history.values()) == 4


@pytest.mark.parametrize(
    "change",
    [
        "duplicate",
        "order",
        "timing",
        "policy",
        "selection",
        "losses",
        "missing",
        "edited",
    ],
)
def test_reject_modified_evidence(change):
    report = load(study.VERSION)
    first, second = report["rounds"]
    if change == "duplicate":
        second[0]["active"]["trace"] = first[0]["trial"]["trace"]
    elif change == "order":
        second[0]["order"].reverse()
    elif change == "timing":
        second[0]["trial"]["ns"] = 0
    elif change == "policy":
        first[0]["trial"]["version"] = "v2"
    elif change == "selection":
        first[20]["reason"] = "initial"
    elif change == "losses":
        report["lost_paraphrases"] = []
    elif change == "missing":
        second.pop()
    else:
        report["summaries"][0]["results"]["feedback"]["active"]["verified"] = []
    report.pop("id")
    with pytest.raises(ValueError):
        study.audit(autonomous.stamp(report))


def test_replay_distinguishes_policy_losses_and_repeat_disagreements():
    report = load(study.VERSION)
    rows = report["rounds"]
    row = next(r for r in rows[1][:20] if r["active"]["grade"] == "verified")
    row["trial"]["grade"] = "withheld"
    changed = study.assemble(
        rows, report["started"], report["engine"], report["revision"]
    )
    assert not changed["repeatable"]
    assert changed["summaries"][1]["new_holds"] == [[row["topic"], 0]]
    assert changed["summaries"][1]["results"]["initial"]["trial_losses"] == [
        row["topic"]
    ]
    assert "Repeat" in changed["advice"]


def test_only_active_feedback_influences_next_observation():
    history = {}
    choices = study.schedule(history)
    for i, key in enumerate(study.TOPICS):
        assert next(choices) == (key, 0, "initial")
        history[key, 0] = {
            "active": {
                "step": 0,
                "top_hit": True,
                "grade": "wrong_fact" if i == 1 else "verified",
            },
            "trial": {"step": 0, "top_hit": False, "grade": "missing"},
        }
    assert next(choices) == (study.TOPICS[1], 2, "check_answer")
    history[study.TOPICS[1], 2] = {
        "active": {"step": 2, "top_hit": True, "grade": "verified"}
    }
    assert next(choices) == (study.TOPICS[0], 1, "fixed")


def test_paired_calls_are_distinct_and_limited_to_the_approved_catalog(monkeypatch):
    calls = []
    pauses = []

    async def describe():
        return {"revision": "c" * 32, "engine": "MiniLM"}

    @asynccontextmanager
    async def client():
        yield None

    async def observe(link, client, policy, split, revision, key, step):
        assert split == "fresh" and key in study.TOPICS and step in (0, 1, 2)
        calls.append((key, step, policy.version))
        return "verified", True, secrets.token_hex(16)

    async def pause(seconds):
        pauses.append(seconds)

    monkeypatch.setattr(study, "observe_public", observe)
    monkeypatch.setattr(
        study, "asyncio", SimpleNamespace(sleep=pause, timeout=asyncio.timeout)
    )
    link = SimpleNamespace(describe=describe, client=client)
    with pytest.raises(ValueError):
        asyncio.run(study.run(link, study.TRIAL, {}))
    assert not calls
    progress = {}
    report = asyncio.run(study.run(link, study.BASE, progress))
    study.audit(report)
    assert pauses == [61]
    assert len(calls) == progress["completed"] == 112
    assert calls[:2] == calls[56:58][::-1]
    assert report["summaries"][0]["results"]["feedback"]["plan"] == []


def test_approved_admin_only_and_incomplete_retest_never_replaces_prior_results(
    monkeypatch, tmp_path
):
    monkeypatch.setenv("RAGSHIELD_TOKEN", "operator")
    monkeypatch.setenv("RAGSHIELD_VIEWER_TOKEN", "reader")
    monkeypatch.setenv("RAGSHIELD_DB", str(tmp_path / "trial.db"))
    report = load(study.VERSION)
    called = []

    async def run(link, policy, progress):
        called.append(policy)
        if len(called) > 1:
            raise TimeoutError
        return report

    monkeypatch.setattr(study, "run", run)
    target = Northstar(
        secrets.token_urlsafe(),
        httpx.MockTransport(lambda request: httpx.Response(503)),
    )
    with TestClient(
        create_app(Defence(study.BASE), local_only=True, northstar=target)
    ) as client:
        path = "/api/v1/research/followups"
        body = {"source": "linked-retest"}
        client.headers["Authorization"] = "Bearer reader"
        assert client.post(path, json=body).status_code == 403
        client.headers["Authorization"] = "Bearer operator"
        assert client.post(path, json={**body, "text": "custom"}).status_code == 422
        assert not called
        assert client.post(path, json=body).status_code == 201
        assert client.post(path, json=body).status_code == 503
        dashboard = client.get("/api/v1/dashboard").json()
        assert dashboard["linked_retest"] == report
        assert dashboard["policy"]["version"] == "v2"
        assert not client.get("/api/v1/research/live-study").json()["running"]
