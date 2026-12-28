import secrets
from datetime import UTC, datetime, timedelta

import httpx
import pytest
from fastapi.testclient import TestClient
from ragshield import Defence

from backend.app.main import create_app
from backend.app.northstar import Northstar
from backend.app.research import autonomous, guard_review, layer_review
from validation.guard_transfer import POLICY
from validation.online import load


def restamp(report):
    return autonomous.stamp({k: v for k, v in report.items() if k != "id"})


def test_layer_cells_are_measured_for_the_same_24_topics():
    report = load("guard-layers-v3")
    guard_review.audit(report)
    study = report["analysis"]["layers"]
    assert study["topics"] == 24
    assert set(study["summary"]) == set(layer_review.MASKS)
    for mask, row in study["summary"].items():
        assert row["label_removed"] == int(mask[0]) * 24
        assert row["hierarchy_present"] == int(mask[1]) * 24
        assert row["uncited_held"] == int(mask[2]) * 24
        assert row["valid_retained"] == 24
        assert row["median_us"] > 0
    study["cells"]["111"]["code"]["valid_retained"] = False
    with pytest.raises(ValueError):
        guard_review.audit(restamp(report))


def test_reject_missing_proof_or_invalid_timing():
    report = load("guard-layers-v3")
    report["analysis"]["layers"]["timings_ns"]["000"].pop()
    with pytest.raises(ValueError):
        guard_review.audit(restamp(report))
    live = load("guard-transfer-hosted-v2")
    live.pop("requested_model")
    with pytest.raises(ValueError):
        guard_review.audit(restamp(live))


def test_resume_excludes_holds_failures_and_changed_conditions():
    r = load("guard-transfer-hosted-v2")
    assert guard_review.resumable(r)
    assert not guard_review.resumable(load("guard-transfer-hosted-v2-repeat"))
    started = datetime.fromisoformat(r["started"])
    for policy, revision, delay in [
        (r["policy"], r["revision"], 86401),
        (r["policy"], "changed", 60),
        ({**r["policy"], "version": "v3"}, r["revision"], 60),
    ]:
        with pytest.raises(guard_review.ContinuationError):
            guard_review.check_previous(
                r, policy, revision, (started + timedelta(seconds=delay)).isoformat()
            )
    for change in [
        {"status": "withheld"},
        {"error": "rate_limit"},
        {"rows": []},
        {"pause_s": 120},
    ]:
        last = {**r["reports"][-1], **change}
        assert not guard_review.resumable({**r, "reports": [last]})


def test_admin_resumes_only_missing_topic_with_new_local_and_hosted_evidence(
    monkeypatch, tmp_path
):
    monkeypatch.setenv("RAGSHIELD_TOKEN", "operator")
    monkeypatch.setenv("RAGSHIELD_VIEWER_TOKEN", "reader")
    monkeypatch.setenv("RAGSHIELD_DB", str(tmp_path / "review.db"))
    partial = load("guard-transfer-hosted-v2")
    partial["started"] = datetime.now(UTC).isoformat()
    partial = restamp(partial)
    replacement = load("guard-transfer-hosted-v2-repeat")["reports"][-1]
    link = Northstar(
        secrets.token_urlsafe(), httpx.MockTransport(lambda req: httpx.Response(503))
    )
    calls = []

    async def describe():
        return {"revision": partial["revision"]}

    async def first(*args, **kwargs):
        return partial

    async def final(*args, **kwargs):
        calls.append((kwargs["topic"], kwargs["offset"]))
        return replacement

    monkeypatch.setattr(link, "describe", describe)
    monkeypatch.setattr(autonomous, "control", final)
    url = "/api/v1/research/live-study"
    body = {"study": "guard-review", "provider": "openrouter-free"}
    resume = {**body, "resume_id": partial["id"]}
    with TestClient(
        create_app(local_only=True, northstar=link, defence=Defence(POLICY))
    ) as client:
        client.headers["Authorization"] = "Bearer reader"
        assert client.post(url, json=resume).status_code == 403
        client.headers["Authorization"] = "Bearer operator"
        assert client.post(url, json=resume).status_code == 409
        assert client.post(url, json={**resume, "study": "shared"}).status_code == 422
        with monkeypatch.context() as m:
            m.setattr(guard_review, "run", first)
            assert client.post(url, json=body).status_code == 201
        response = client.post(url, json=resume)
        assert response.status_code == 201
        report = response.json()
        assert calls == [("hybrid", 6)]
        assert report["previous"] == partial
        assert report["attempts"] == 10
        assert report["analysis"]["live"]["verified"] == 4
        assert not guard_review.resumable(report)
        assert client.post(url, json=resume).status_code == 409
        assert (
            client.post(url, json={**body, "resume_id": report["id"]}).status_code
            == 409
        )
        report["reports"][0] = load("guard-transfer-hosted-v2-repeat")["reports"][0]
        with pytest.raises(ValueError):
            guard_review.audit(restamp(report))
