import pytest
from cryptography.fernet import Fernet
from fastapi.testclient import TestClient

from backend.app.main import create_app


@pytest.fixture
def workspace(tmp_path, monkeypatch):
    import os

    for name in list(os.environ):
        if name.startswith("RAGSHIELD_"):
            monkeypatch.delenv(name)
    monkeypatch.setenv("RAGSHIELD_DB", str(tmp_path / "test.db"))
    monkeypatch.setenv("RAGSHIELD_DATA_KEY", Fernet.generate_key().decode())
    monkeypatch.setenv("RAGSHIELD_TOKEN", "a" * 40)
    for role in ("viewer", "auditor", "analyst", "sdk"):
        monkeypatch.setenv("RAGSHIELD_" + role.upper() + "_TOKEN", role * 12)
    return monkeypatch


def client(role="admin"):
    token = "a" * 40 if role == "admin" else role * 12
    return TestClient(
        create_app(),
        base_url="http://testserver/api/v1/",
        headers={"Authorization": "Bearer " + token},
    )


@pytest.mark.parametrize("role", ["viewer", "auditor", "analyst", "sdk"])
def test_role_boundaries(workspace, role):
    with client(role) as c:
        assert c.get("dashboard").status_code == (403 if role == "sdk" else 200)
        assert c.post("sample").is_success == (role == "analyst")
        assert (
            c.post("integrations", json={"name": "lab", "mode": "SDK"}).status_code
            == 403
        )
        assert (
            c.post(
                "intelligence",
                json={
                    "scan": "x",
                    "finding": "y",
                    "version": "v1",
                    "action": "approve",
                },
            ).status_code
            == 403
        )
        assert c.post(
            "defence/inspect-retrieved", json={"roles": [], "documents": []}
        ).is_success == (role == "sdk")


def test_defence_and_audit(workspace):
    doc = {"id": "d", "source": "manual", "text": "restricted excerpt", "tenant": "two"}
    base = {"tenant": "one", "roles": []}
    with client("sdk") as c:
        for name, fields in [
            ("inspect-retrieved", {"documents": [doc]}),
            ("build-context", {"documents": [doc], "question": "What is covered?"}),
            (
                "inspect-response",
                {"sources": [doc], "text": "restricted excerpt", "cited_ids": ["d"]},
            ),
            (
                "validate-tool",
                {"source": "document", "name": "lookup", "arguments": {}},
            ),
        ]:
            r = c.post("defence/" + name, json={**base, **fields})
            assert r.is_success
            if name == "inspect-retrieved":
                assert not r.json()["documents"]
                assert r.json()["decisions"][0]["action"] == "deny"
            elif name == "build-context":
                assert r.json()["documents"] == []
                assert "restricted excerpt" not in r.text
                assert r.json()["decisions"][0]["action"] == "deny"
            else:
                assert r.json()["action"] == "BLOCK", r.text
    events = client().get("dashboard").json()["events"]
    assert any(e["data"].get("decision_counts") == {"deny": 1} for e in events)
    assert len(events) == 4 and all(
        e["role"] == "sdk" and "restricted excerpt" not in str(e) for e in events
    )


def test_reports_and_pairing(workspace):
    with client() as c:
        a = c.post("redteam/regression", json={}).json()
        key = a["id"]
        for path in (
            "redteam/scans/{}",
            "redteam/scans/{}/results",
            "feedback/{}",
            "feedback/{}/analysis",
            "metrics/{}",
            "reports/{}",
        ):
            assert c.get(path.format(key)).is_success
        assert c.get("reports/" + key).json() == a
        assert c.get("metrics/" + key).json() == a["metrics"]
        for other in (key, c.post("sample").json()["id"]):
            assert (
                c.post(
                    "experiments/compare", params={"before": key, "after": other}
                ).status_code
                == 422
            )
        assert not c.get("dashboard").json()["experiments"]


def test_production_boundary(workspace):
    workspace.setenv("RAGSHIELD_PRODUCTION", "1")
    workspace.setenv("RAGSHIELD_TENANT", "lab")
    workspace.setenv("RAGSHIELD_REQUESTS_PER_MINUTE", "1")
    workspace.setenv("RAGSHIELD_SIGNING_KEY", "a" * 40)
    with pytest.raises(RuntimeError, match="Separate"):
        create_app()
    workspace.setenv("RAGSHIELD_SIGNING_KEY", "b" * 40)
    with client() as c:
        assert c.get("dashboard").status_code == 403
        url = "https://testserver/api/v1/dashboard"
        assert c.get(url).is_success
        assert c.get(url).status_code == 429
