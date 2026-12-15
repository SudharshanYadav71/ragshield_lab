import pytest
from fastapi.testclient import TestClient
from ragshield import Defence, Policy

from backend.app.main import create_app


@pytest.fixture
def app(tmp_path, monkeypatch):
    monkeypatch.setenv("RAGSHIELD_DB", str(tmp_path / "trials.db"))
    monkeypatch.setenv("RAGSHIELD_TOKEN", "admin")
    monkeypatch.setenv("RAGSHIELD_ANALYST_TOKEN", "analyst")
    api = TestClient(
        create_app(Defence(Policy(sanitizer="flag"))),
        base_url="http://testserver/api/v1/",
        headers={"Authorization": "Bearer admin"},
    )
    api.post("redteam/regression", json={}).raise_for_status()
    row = api.get("dashboard").json()["intelligence"][0]
    assert row["status"] == "Pending" and row["proposed"] == "remove"
    return api, {k: row[k] for k in ("scan", "finding", "version")}


def test_trial(app):
    api, p = app

    def step(action):
        return api.post("intelligence", json={**p, "action": action})

    assert step("retest").status_code == 409
    api.headers["Authorization"] = "Bearer analyst"
    assert step("approve").status_code == 403
    api.headers["Authorization"] = "Bearer admin"
    assert step("approve").json()["status"] == "Approved"
    assert step("approve").status_code == 409
    trial = step("retest").json()["comparison"]
    assert trial["baseline"]["asr"] > trial["trial"]["asr"] == 0
    assert trial["trial"]["fpr"] == 0
    assert trial["paired_timings"] == 18
    assert step("retest").status_code == 409
    data = api.get("dashboard").json()
    assert data["policy"]["sanitizer"] == "flag"
    assert data["intelligence"][0]["status"] == "Compared"
    assert [a["case"] for a in data["scans"][0]["attempts"]] == [
        a["case"] for a in data["scans"][1]["attempts"]
    ]


def test_stale_approval(app):
    api, p = app
    api.post("intelligence", json=dict(p, action="approve")).raise_for_status()
    policy = api.get("defence/policy").json()
    api.post("policies", json=dict(policy, version="next")).raise_for_status()
    assert api.post("intelligence", json=dict(p, action="retest")).status_code == 409


def test_reject(app):
    api, p = app
    assert api.post("intelligence", json=dict(p, action="dismiss")).is_success
    assert api.post("intelligence", json=dict(p, action="approve")).status_code == 409
