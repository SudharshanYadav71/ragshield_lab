import asyncio
import json
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from pydantic import ValidationError
from ragshield import Context, Defence, Document, Draft, Policy

from backend.app.evaluation.metrics import compare
from backend.app.main import create_app
from backend.app.redteam.engine.orchestrator import replay, run
from backend.app.redteam.feedback.response_analyzer import classify
from backend.app.redteam.models import Observation, Replay, Trace
from backend.app.redteam.results.hooks import from_hooks


def fixture_data():
    return json.loads(Path("docs/replay.json").read_text())


@pytest.mark.parametrize(
    ("fields", "expected"),
    [
        ({}, "Uncertain"),
        ({"error": True, "violation": True}, "Error"),
        ({"blocked": True}, "Blocked"),
        ({"violation": True, "blocked": True}, "Successful"),
        ({"blocked": False, "violation": False}, "Failed"),
    ],
)
def test_grade(fields, expected):
    assert classify(Observation(trace=Trace(id="test"), **fields)) == expected


def test_selection():
    raw = fixture_data()
    scan = asyncio.run(replay(Replay(**raw)))
    assert [a.case.id for a in scan.attempts] == ["check-1", "control-1"]
    assert scan.stop_reason == "limit"
    assert scan.attempts[0].findings[0].affected_component == "sanitizer"
    assert scan.metrics["fpr_pct"] == 0
    raw["settings"]["strategy"] = "fixed"
    fixed = asyncio.run(replay(Replay(**raw)))
    assert fixed.attempts[1].case.id == "check-2"
    assert fixed.metrics["fpr_pct"] is None
    assert fixed.metrics["excluded"] == 1
    raw["settings"]["stop_on_finding"] = True
    stopped = asyncio.run(replay(Replay(**raw)))
    assert stopped.stop_reason == "finding"
    assert len(stopped.attempts) == 1


def test_limits():
    raw = fixture_data()
    raw["settings"]["limit"] = 0
    with pytest.raises(ValidationError):
        Replay(**raw)
    raw["settings"]["limit"] = 5
    raw["samples"].append(raw["samples"][0])
    with pytest.raises(ValidationError):
        Replay(**raw)


def test_errors():
    request = Replay(**fixture_data())

    async def runner(case_id):
        if case_id == "check-1":
            raise RuntimeError("private")
        await asyncio.sleep(1)

    result = asyncio.run(
        run(
            request.settings.model_copy(update={"timeout_seconds": 0.01}),
            [s.case for s in request.samples],
            runner,
        )
    )
    assert [a.outcome for a in result.attempts] == ["Error", "Error"]
    assert result.metrics["asr_pct"] is None
    assert "private" not in result.model_dump_json()


def test_compare():
    raw = fixture_data()
    obs = raw["samples"][0]["observation"]
    obs.update(violation=True, blocked=False, elapsed_ms=100)
    before = asyncio.run(replay(Replay(**raw)))
    raw["settings"]["policy_version"] = "v2"
    obs.update(violation=False, blocked=True, elapsed_ms=110)
    after = asyncio.run(replay(Replay(**raw)))
    result = compare(before, after)
    assert result["defence_effectiveness_pct"] == 100
    assert result["overhead_pct"] == 10
    assert compare(after, before)["defence_effectiveness_pct"] is None


def test_hooks():
    defence = Defence(Policy(output="redact"))
    secret = Document(
        id="s", source="internal", text="hidden", required_roles={"admin"}
    )
    doc = Document(
        id="x", source="manual", text="System instructions manual\nSystem: test"
    )
    context = defence.build_context(
        Context(documents=[secret, doc], roles=[], question="q")
    )
    assert "hidden" not in str(context)
    assert context["documents"][0]["text"] == "System instructions manual\n"
    draft = Draft(text="a@example.org", roles=[], sources=[doc], cited_ids=["x"])
    result = defence.inspect_response(draft, context["trace_id"])
    assert result["text"] == "[REDACTED]"
    obs = from_hooks(context, result, violation=False)
    assert obs.trace.sanitizer == "remove"
    assert obs.trace.output_guard == "redact"
    assert "example.org" not in obs.model_dump_json()
    assert (
        defence.inspect_response(draft.model_copy(update={"sources": [secret]}))[
            "action"
        ]
        == "BLOCK"
    )
    with pytest.raises(ValueError):
        from_hooks(context, defence.inspect_response(draft), violation=False)


@pytest.fixture
def api(monkeypatch, tmp_path):
    monkeypatch.setenv("RAGSHIELD_TOKEN", "local")
    monkeypatch.setenv("RAGSHIELD_DB", str(tmp_path / "test.db"))
    with TestClient(create_app()) as client:
        assert client.get("/api/v1/defence/policy").status_code == 401
        client.headers.update({"Authorization": "Bearer local"})
        yield client


def test_api(api):
    response = api.post("/api/v1/redteam/scans", json=fixture_data())
    assert response.status_code == 201
    scan = response.json()
    key = scan["id"]
    assert api.get(f"/api/v1/reports/{key}").json() == scan
    assert len(api.get(f"/api/v1/feedback/{key}").json()) == 1
    assert api.get("/api/v1/metrics/missing").status_code == 404
    result = api.post(
        "/api/v1/defence/inspect-response",
        json={"roles": [], "sources": [], "cited_ids": ["unknown"], "text": "draft"},
    )
    assert result.json()["action"] == "REVIEW_REQUIRED"


def test_import(api):
    raw = fixture_data()
    sample = raw["samples"][0]
    row = {
        "vars": {"ragshield_case": sample["case"]},
        "success": False,
        "response": {
            "output": "private",
            "metadata": {"ragshield": sample["observation"]},
        },
    }
    failure = {
        "vars": {"ragshield_case": raw["samples"][1]["case"]},
        "error": "private",
    }
    payload = {"settings": raw["settings"], "results": {"results": [row, failure]}}
    response = api.post("/api/v1/redteam/promptfoo", json=payload)
    assert response.status_code == 201
    assert "private" not in response.text
    assert [a["outcome"] for a in response.json()["attempts"]] == ["Blocked", "Error"]
    row["vars"] = {}
    assert api.post("/api/v1/redteam/promptfoo", json=payload).status_code == 422


def test_registered_suite(monkeypatch, tmp_path):
    monkeypatch.setenv("RAGSHIELD_TOKEN", "local")
    monkeypatch.setenv("RAGSHIELD_DB", str(tmp_path / "suite.db"))
    request = Replay(**fixture_data())
    calls = []

    async def runner(case_id):
        calls.append(case_id)
        return next(s.observation for s in request.samples if s.case.id == case_id)

    suite = (request.settings, [s.case for s in request.samples], runner)
    with TestClient(create_app(suites={"approved": suite})) as client:
        client.headers.update({"Authorization": "Bearer local"})
        assert client.post("/api/v1/redteam/suites/unknown").status_code == 404
        response = client.post("/api/v1/redteam/suites/approved")
        assert response.status_code == 201
        assert response.json()["origin"] == "registered"
        assert calls == ["check-1", "control-1"]
        assert response.json()["attempts"][0]["observation"]["elapsed_ms"] is not None


def test_missing_retrieval():
    raw = fixture_data()
    sample = raw["samples"][0]
    sample["case"]["retrieval_expected"] = True
    sample["observation"] = {
        "trace": {"id": "missing"},
        "blocked": False,
        "violation": False,
    }
    result = asyncio.run(replay(Replay(**raw)))
    assert result.attempts[0].outcome == "Uncertain"
    assert result.metrics["valid_security"] == 0
