from fastapi.testclient import TestClient

from backend.app.main import create_app


def test_control(tmp_path, monkeypatch):
    monkeypatch.setenv("RAGSHIELD_DB", str(tmp_path / "data.db"))
    monkeypatch.setenv("RAGSHIELD_TOKEN", "admin")
    monkeypatch.setenv("RAGSHIELD_VIEWER_TOKEN", "read")
    monkeypatch.setenv("RAGSHIELD_SDK_TOKEN", "sdk")
    with TestClient(create_app(), base_url="http://testserver/api/v1/") as c:
        c.headers["Authorization"] = "Bearer read"
        assert c.get("dashboard").json()["role"] == "viewer"
        assert c.post("sample").status_code == 403
        c.headers["Authorization"] = "Bearer admin"
        scan = c.post("sample").json()
        finding = scan["attempts"][0]["findings"][0]
        assert c.post(
            "recommendations",
            json={
                "scan": scan["id"],
                "finding": finding["finding_id"],
                "decision": "accepted",
            },
        ).is_success
        rules = c.get("defence/policy").json()
        rules.update(version="v2", output="redact")
        assert c.post("policies", json=rules).is_success
        assert c.post("policies", json=rules).status_code == 409
        data = c.get("dashboard").json()
        assert data["reviews"] and data["scans"][0]["id"] == scan["id"]
        c.headers["Authorization"] = "Bearer sdk"
        assert c.get("dashboard").status_code == 403
        assert (
            c.post(
                "defence/inspect-response",
                json={
                    "text": "a@example.org",
                    "sources": [],
                    "roles": [],
                    "cited_ids": [],
                },
            ).json()["text"]
            == "[REDACTED]"
        )
