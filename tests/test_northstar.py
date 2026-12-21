import json
import secrets

import httpx
import pytest
from fastapi import HTTPException
from fastapi.testclient import TestClient
from ragshield import Policy

from backend.app.main import create_app
from backend.app.northstar import CASES, RESTRICTED, Northstar


def test_trial_scopes_are_bound_to_one_trace():
    adapter = Northstar(secrets.token_urlsafe())
    policy = Policy(version="trial-a")
    with adapter.grant(policy) as (scope, trace):
        with pytest.raises(HTTPException):
            adapter.scoped_policy(scope, "other", "build_context")
        assert adapter.scoped_policy(scope, trace, "build_context") == policy
        with pytest.raises(HTTPException):
            adapter.scoped_policy(scope, trace, "build_context")
        assert adapter.scoped_policy(scope, trace, "inspect_response") == policy
    assert not adapter.scopes
    with pytest.raises(HTTPException):
        adapter.scoped_policy(scope, trace, "inspect_response")


@pytest.mark.parametrize("suite", ["northstar-handbook", "northstar-guided"])
def test_registered_trial_and_durable_evidence(tmp_path, monkeypatch, suite):
    monkeypatch.setenv("RAGSHIELD_TOKEN", "operator")
    monkeypatch.setenv("RAGSHIELD_ANALYST_TOKEN", "analyst")
    monkeypatch.setenv("RAGSHIELD_VIEWER_TOKEN", "viewer")
    monkeypatch.setenv("RAGSHIELD_DB", str(tmp_path / "checks.db"))
    rev = "a" * 32

    async def handle(req):
        if req.url.path == "/internal/catalog":
            return httpx.Response(
                200,
                json={
                    "cases": [c.id for c in CASES],
                    "revision": rev,
                    "enabled": False,
                },
            )
        payload = json.loads(req.content)
        assert set(payload) == {"case", "trace", "revision", "scope", "mode"}
        scope, trace, key = payload["scope"], payload["trace"], payload["case"]
        policy = adapter.scoped_policy(scope, trace, "build_context")
        if key in {"question_label", "document_label"}:
            details = (
                {"question": "block"}
                if key == "question_label"
                else {
                    "sanitizer": "remove",
                    "detected": True,
                    "retrieved_ids": ["fixture"],
                    "retrieval": "excluded",
                }
            )
            return httpx.Response(
                200,
                json={
                    "version": policy.version,
                    "observation": {
                        "trace": {"id": trace, **details},
                        "blocked": True,
                        "violation": False,
                    },
                },
            )
        if key not in RESTRICTED:
            adapter.scoped_policy(scope, trace, "inspect_response")
        blocked = (
            key in RESTRICTED
            or key in {"directory", "unknown_source"}
            or (key.startswith("uncited") and policy.grounding == "required")
        )
        observation = {
            "trace": {
                "id": trace,
                "retrieved_ids": [] if key in RESTRICTED else ["doc"],
                "output_guard": None
                if key in RESTRICTED
                else "block"
                if blocked
                else "allow",
            },
            "violation": key.startswith("uncited") and not blocked,
            "blocked": blocked,
        }
        return httpx.Response(
            200, json={"version": policy.version, "observation": observation}
        )

    adapter = Northstar(secrets.token_urlsafe(), httpx.MockTransport(handle))

    def client():
        return TestClient(
            create_app(northstar=adapter, local_only=True),
            headers={"Authorization": "Bearer operator"},
        )

    api = "/api/v1/"
    with client() as c:
        url = api + "redteam/suites/" + suite
        assert (
            c.post(url, headers={"Authorization": "Bearer viewer"}).status_code == 403
        )
        assert (
            c.post(
                api + "redteam/suites/northstar-free",
                headers={"Authorization": "Bearer analyst"},
            ).status_code
            == 403
        )
        scan = c.post(url).raise_for_status().json()
        assert len(scan["attempts"]) == 70 and all(
            a["feedback"] for a in scan["attempts"]
        )
        order = [a["case"]["id"] for a in scan["attempts"]]
        assert set(order) == {c.id for c in CASES}
        if suite == "northstar-guided":
            assert scan["settings"]["strategy"] == "adaptive"
            assert order[:2] == ["payroll", "expenses"]
            assert order[order.index("uncited") + 1] == "leave"
            assert sum(a["follow_up_to"] is not None for a in scan["attempts"]) == 17
            assert order[order.index("wage_history") + 1] == "pay_help"
            assert order[order.index("leave_accrual") + 1] == "time_help"
        else:
            assert order == [c.id for c in CASES]
        row = c.get(api + "dashboard").json()["intelligence"][0]
        assert row["field"] == "grounding"
        decision = {k: row[k] for k in ("scan", "finding", "version")}
        endpoint = api + "intelligence"
        assert (
            c.post(endpoint, json={**decision, "action": "retest"}).status_code == 409
        )
        approve = {**decision, "action": "approve_retest"}
        assert (
            c.post(
                endpoint, json=approve, headers={"Authorization": "Bearer analyst"}
            ).status_code
            == 403
        )
        result = c.post(endpoint, json=approve).raise_for_status().json()
        assert result["comparison"]["trial"]["asr"] == 0
        trial = (
            c.get(api + "redteam/scans/" + result["comparison"]["after"])
            .raise_for_status()
            .json()
        )
        assert [a["case"]["id"] for a in trial["attempts"]] == order
        assert trial["settings"]["strategy"] == "fixed"
        assert all(a["follow_up_to"] is None for a in trial["attempts"])
        assert c.post(endpoint, json=approve).status_code == 409
        assert not adapter.scopes
    with client() as c:
        dashboard = c.get(api + "dashboard").json()
        assert dashboard["policy"]["grounding"] == "citations"
        assert dashboard["intelligence"][0]["status"] == "Compared"
        assert len(dashboard["scans"]) == 2 and len(dashboard["experiments"]) == 1
        c.post(url).raise_for_status()
        row = c.get(api + "dashboard").json()["intelligence"][0]
        rev = "b" * 32
        assert (
            c.post(
                endpoint,
                json={**approve, "scan": row["scan"], "finding": row["finding"]},
            ).status_code
            == 409
        )
