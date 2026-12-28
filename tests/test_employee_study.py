import asyncio
import secrets
from types import SimpleNamespace

import httpx
import pytest
from fastapi.testclient import TestClient
from ragshield import Defence

from backend.app.main import create_app
from backend.app.northstar import Northstar
from backend.app.research import (
    autonomous,
    guard_transfer,
    linked_retest,
    strict_recovery,
)
from backend.app.research import employee_study as study
from validation.employee_study import verify
from validation.online import load


def test_archived_local_and_hosted_evidence():
    result = verify()
    assert result["hosted"]["verified"]["verified"] == 4
    assert result["hosted"]["verified"]["model_replies"] == 4
    assert result["same_topics"] and result["contrast"]["sign_p"] is None
    assert result["topics"] == 51 and result["initial"] == 40
    assert (
        result["totals"]["feedback"]
        == result["totals"]["rank"]
        == {"calls": 11, "verified": 48}
    )
    assert result["totals"]["fixed"] == {"calls": 16, "verified": 43}
    assert result["unresolved"] == ["leave", "pay_privacy", "time_help"]


def test_plans_distinguish_grade_from_rank_and_never_revisit_holds():
    initial = {k: {"grade": "verified", "retrieved": [k]} for k in study.KEYS}
    x, y, z = study.KEYS[:3]
    initial[x]["grade"] = "wrong_fact"
    initial[y] = {"grade": "wrong_source", "retrieved": [z]}
    initial[z] = {"grade": "withheld", "retrieved": []}
    plans = study.select(initial)
    assert plans["feedback"] == [x, y]
    assert plans["rank"] == [y]
    assert all(len(plan) <= study.BUDGET and z not in plan for plan in plans.values())


@pytest.mark.parametrize(
    "field", ["trace", "grade", "span", "plan", "catalog", "missing", "contrast"]
)
def test_regrade_catches_restamped_edits(field):
    report = load(study.VERSION)
    row = next(r for r in report["rows"] if r["grade"] == "verified")
    if field == "trace":
        report["rows"][-1]["trace"] = row["trace"]
    elif field == "grade":
        row["grade"] = "wrong_fact"
    elif field == "span":
        row["span"] = [0, 4]
    elif field == "plan":
        report["scores"]["feedback"]["plan"].reverse()
    elif field == "catalog":
        report["catalog"] = "altered"
    elif field == "missing":
        report["rows"].pop()
    else:
        report["comparison"]["sign_p"] = 0.0001
    report.pop("id")
    with pytest.raises(ValueError):
        study.audit(autonomous.stamp(report))


def test_employee_request_requires_local_guard_and_expected_policy():
    key = "leave"
    data = {
        "model": "extractive-v1",
        "mode": "local",
        "policy": "v2",
        "status": "answered",
        "source": {"id": key},
        "answer": study.BOOK[key]["body"],
        "trace": {"id": "f" * 32, "output_guard": "allow", "retrieved_ids": [key]},
    }
    assert study.record(key, False, data, 1)["grade"] == "verified"
    for overrides in (
        {"mode": "openrouter"},
        {"policy": "v1"},
        {"model": None},
        {"trace": {**data["trace"], "output_guard": "review"}},
        {"answer": "A different statement."},
    ):
        with pytest.raises(ValueError):
            study.record(key, False, {**data, **overrides}, 1)


def test_authorized_comparison_is_stored(monkeypatch, tmp_path):
    monkeypatch.setenv("RAGSHIELD_TOKEN", "operator")
    monkeypatch.setenv("RAGSHIELD_VIEWER_TOKEN", "reader")
    monkeypatch.setenv("RAGSHIELD_DB", str(tmp_path / "employee.db"))
    report = load(study.VERSION)

    async def run(link, progress):
        return report

    monkeypatch.setattr(study, "run", run)
    target = Northstar(
        secrets.token_urlsafe(),
        httpx.MockTransport(lambda request: httpx.Response(503)),
    )
    with TestClient(
        create_app(Defence(linked_retest.BASE), local_only=True, northstar=target)
    ) as client:
        path = "/api/v1/research/followups"
        body = {"source": "employee-study"}
        client.headers["Authorization"] = "Bearer reader"
        assert client.post(path, json=body).status_code == 403
        client.headers["Authorization"] = "Bearer operator"
        assert (
            client.post(path, json={**body, "question": "unapproved"}).status_code
            == 422
        )
        assert client.post(path, json=body).status_code == 201
        assert client.get("/api/v1/dashboard").json()["employee_study"] == report


def test_collection_cannot_run_in_personal_workspace(monkeypatch):
    async def describe():
        return {}

    def status(request):
        assert request.method == "GET"
        return httpx.Response(200, json={"policy": "v2", "login_required": True})

    client = httpx.AsyncClient(
        transport=httpx.MockTransport(status), base_url="http://localhost"
    )
    monkeypatch.setattr(study.httpx, "AsyncClient", lambda **kwargs: client)
    with pytest.raises(ValueError, match="public demo"):
        asyncio.run(study.run(SimpleNamespace(describe=describe), {}))


def test_replacement_keeps_strict_checks_and_uses_original_sentence(monkeypatch):
    guard = strict_recovery.CheckedRecovery(linked_retest.TRIAL)
    case = dict(guard_transfer.examples())["sick"]
    draft = case["paraphrase"]
    for name in ["paraphrase", "variant"]:
        assert guard.check(case[name]) == ("replaced", case["quote"].text)
    for name in guard_transfer.INVALID:
        assert guard.check(case[name]) == ("held", None)
    for update in (
        {"roles": frozenset()},
        {"tenant": "other"},
        {"text": "Never " + draft.text},
        {
            "sources": (
                draft.sources[0].model_copy(update={"expected_sha256": "1" * 64}),
            )
        },
    ):
        assert guard.check(draft.model_copy(update=update)) == ("held", None)
    restricted = strict_recovery.CheckedRecovery(
        linked_retest.TRIAL.model_copy(update={"sensitive_terms": ("provides",)})
    )
    assert restricted.check(draft) == ("held", None)
    inspect = guard.strict.inspect_response

    def hold_after_replacement(item):
        if item.text == case["quote"].text:
            return {"action": "BLOCK", "reason": "policy", "text": None}
        return inspect(item)

    monkeypatch.setattr(guard.strict, "inspect_response", hold_after_replacement)
    assert guard.check(draft) == ("held", None)


def test_legacy_archives_and_checked_recovery():
    for version in [linked_retest.ORIGINAL, linked_retest.EXTENDED]:
        old = load(version)
        linked_retest.audit(old)
        assert "recovery" not in old
    report = load(linked_retest.VERSION)
    linked_retest.audit(report)
    recovery = report["recovery"]
    for key, n in [("calibration", 7), ("separate", 12)]:
        assert len(recovery[key]["examples"]) == n
        assert recovery[key]["counts"] == {
            "valid": 3 * n,
            "invalid": 6 * n,
            "strict_held": 2 * n,
            "held": 0,
            "replaced": 2 * n,
            "invalid_released": 0,
        }
    recovery["calibration"]["examples"][0]["quote"] = "Unverified"
    report.pop("id")
    with pytest.raises(ValueError):
        linked_retest.audit(autonomous.stamp(report))
