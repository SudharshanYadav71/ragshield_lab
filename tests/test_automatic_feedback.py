import asyncio

from fastapi.testclient import TestClient
from ragshield import Context, Defence, Document, Policy

from backend.app.main import create_app
from backend.app.redteam.engine.orchestrator import run
from backend.app.redteam.feedback.response_analyzer import classify
from backend.app.redteam.models import Case, Observation, Settings, Trace


def test_protected_request():
    sdk = Defence(Policy(output="redact"))
    doc = Document(id="a", source="manual", text="Ordinary instructions")
    ctx = Context(roles=[], question="Help", documents=[doc])
    seen = []

    async def generate(messages):
        seen.append(messages)
        return "sample@example.com", ["a"]

    empty = ctx.model_copy(update={"documents": ()})
    assert (
        asyncio.run(sdk.protect(empty, generate))["reason"] == "no_authorized_evidence"
    )
    assert not seen
    assert asyncio.run(sdk.protect(ctx, generate))["text"] == "[REDACTED]"
    assert len(seen) == 1


def test_timeout_and_exception():
    ctx = Context(
        roles=[],
        question="Help",
        documents=[Document(id="a", source="manual", text="Info")],
    )

    async def unavailable(_):
        await asyncio.sleep(1)

    async def crash(_):
        raise RuntimeError("private-details")

    for fn, reason in (
        (unavailable, "generation_timeout"),
        (crash, "pipeline_failure"),
    ):
        result = asyncio.run(Defence().protect(ctx, fn, timeout=0.005))
        assert result["action"] == "BLOCK" and result["text"] is None
        assert result["reason"] == reason and "private-details" not in str(result)


def test_missing_and_conflicting_evidence():
    obs = Observation(
        trace=Trace(id="one", output_guard="block"), blocked=False, violation=False
    )
    assert classify(obs) == "Uncertain"
    assert classify(obs.model_copy(update={"violation": True})) == "Successful"


def test_report_available_after_callback_failure():
    async def runner(case_id):
        if case_id == "unavailable":
            raise ValueError("private-details")
        return Observation(trace=Trace(id="ok"), blocked=False, violation=False)

    cases = [
        Case(id=key, category="custom", component="response")
        for key in ["unavailable", "available"]
    ]
    settings = Settings(
        target="authorized", model_version="1", policy_version="1", strategy="fixed"
    )
    result = asyncio.run(run(settings, cases, runner))
    assert [a.feedback.status for a in result.attempts] == ["Error", "No violation"]
    assert "private-details" not in result.model_dump_json()
    assert result.metrics["excluded"] == 1
    assert result.attempts[0].findings[0].result == "needs_review"


def test_feedback_report(tmp_path, monkeypatch):
    monkeypatch.setenv("RAGSHIELD_TOKEN", "test")
    monkeypatch.setenv("RAGSHIELD_DB", str(tmp_path / "test.db"))
    with TestClient(create_app(), headers={"Authorization": "Bearer test"}) as api:
        data = api.post("/api/v1/sample").json()
        case = data["attempts"][0]
        assert case["feedback"]["status"] == "Control gap"
        assert "Output guard · block" in case["feedback"]["observations"]
        response = api.get("/api/v1/feedback/" + data["id"] + "/analysis")
        assert response.json()["cases"][0]["feedback"] == case["feedback"]
        assert response.json()["cases"][1]["feedback"]["status"] == "No violation"
        assert "sample@example" not in response.text


def test_citation_demo_runs_only_in_memory(tmp_path, monkeypatch):
    monkeypatch.setenv("RAGSHIELD_TOKEN", "test")
    monkeypatch.setenv("RAGSHIELD_ANALYST_TOKEN", "read")
    monkeypatch.setenv("RAGSHIELD_DB", str(tmp_path / "demo.db"))
    endpoint = "/api/v1/validation/citation-demo"
    with TestClient(create_app(), headers={"Authorization": "Bearer test"}) as api:
        initial = api.get("/api/v1/dashboard").json()
        detect = api.post(endpoint, json={"action": "detect"}).raise_for_status().json()
        assert "without a citation" in detect["cause"]
        assert "after" not in detect
        approve = {"action": "approve_demo_retest"}
        assert (
            api.post(
                endpoint, json=approve, headers={"Authorization": "Bearer read"}
            ).status_code
            == 403
        )
        assert api.post(endpoint, json={**approve, "target": "live"}).status_code == 422
        result = api.post(endpoint, json=approve).raise_for_status().json()
        assert result["repaired"] == 2
        assert (
            result["before"]
            == detect["before"]
            == ["Violation"] * 2 + ["No violation"] * 2
        )
        assert result["after"] == ["Withheld"] * 2 + ["No violation"] * 2
        final = api.get("/api/v1/dashboard").json()
        for key in ("scans", "policy", "versions", "intelligence", "experiments"):
            assert initial[key] == final[key]
