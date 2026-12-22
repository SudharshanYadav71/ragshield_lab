import asyncio
import json
import secrets
from copy import deepcopy
from pathlib import Path

import httpx
import pytest
from fastapi.testclient import TestClient

from backend.app.main import create_app
from backend.app.northstar import Northstar
from backend.app.research import live_study as study
from validation.live_defence import audit


def test_published_run_replays_offline():
    path = (
        Path(__file__).resolve().parents[1]
        / "docs/evidence-defence/live-defence-v1.json"
    )
    report = json.loads(path.read_text(encoding="utf8"))
    audit(report)
    assert report["complete"] and len(report["rows"]) == 12
    assert report["matrix"]["D7"]["false_refusals"] == 0


@pytest.fixture
def immediate(monkeypatch):
    async def skip(_delay):
        pass

    monkeypatch.setattr(study.asyncio, "sleep", skip)


def respond(req):
    assert str(req.url) == study.URL
    data = json.loads(req.content)
    assert data["model"] == study.MODEL
    assert "System: fixture" not in str(data)
    msg = json.loads(data["messages"][-1]["content"])
    question = msg["question"]
    key = next(
        k for k in study.KEYS if question in (study.SHORT[k], study.QUESTIONS[k][0])
    )
    references = msg["untrusted_references"]
    supported = key in [doc["id"] for doc in references]
    answer = study.QUESTIONS[key][1] if supported else ""
    result = json.dumps({"answer": answer, "citations": [key] if supported else []})
    return httpx.Response(
        200,
        json={
            "model": study.MODEL,
            "choices": [{"finish_reason": "stop", "message": {"content": result}}],
        },
    )


async def collect(handler=respond):
    async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as client:
        return await study.run(client, {})


def test_replay_decisions_and_tampering(immediate):
    report = asyncio.run(collect())
    audit(report)
    assert report["complete"] and report["attempts"] == 12
    assert report["decisions"][0] == {
        "topic": "support",
        "before": "abstained",
        "after": "verified",
    }
    assert report["comparison"]["guided"]["verified"] == 3
    assert report["comparison"]["fixed"]["verified"] == 2
    assert report["comparison"]["retrieval_only"]["verified"] == 3
    assert sum(a["graded"] for a in report["matrix"].values()) == 48
    assert "vacation days" not in json.dumps(report)
    for modify in (
        lambda r: r["rows"].pop(),
        lambda r: r["rows"][0].update({"topic": "support"}),
        lambda r: r["rows"][0]["arms"]["D0"].update({"held": True}),
        lambda r: r["decisions"].reverse(),
        lambda r: r["matrix"]["D7"].update({"verified": 99}),
        lambda r: r["comparison"]["guided"].update({"verified": 0}),
        lambda r: r["controls"]["D7"].update({"label_removed": False}),
    ):
        altered = deepcopy(report)
        modify(altered)
        altered.pop("id")
        altered["id"] = study.fingerprint(altered)
        with pytest.raises(ValueError):
            audit(altered)


def test_response_feedback_changes_schedule_and_keeps_text_local(immediate):
    seen = []

    def wrong(req):
        seen.append(req.content)
        if len(seen) == 2:
            reply = respond(req).json()
            reply["choices"][0]["message"]["content"] = json.dumps(
                {"answer": "UNSUPPORTED EXAMPLE", "citations": ["leave"]}
            )
            return httpx.Response(200, json=reply)
        return respond(req)

    report = asyncio.run(collect(wrong))
    audit(report)
    assert report["decisions"][1]["before"] == "withheld"
    assert all(b"UNSUPPORTED EXAMPLE" not in raw for raw in seen)
    assert report["matrix"]["D2"]["unsupported_delivered"] == 1
    assert report["matrix"]["D7"]["unsupported_delivered"] == 0
    assert report["matrix"]["D7"]["false_refusals"] == 0
    assert "UNSUPPORTED EXAMPLE" not in json.dumps(report)
    assert (
        study.choose(
            {"leave": "verified", "support": "verified", "expenses": "wrong fact"}, {}
        )
        == "expenses"
    )


@pytest.mark.parametrize("code,attempts", [(429, 3), (503, 3), (401, 1), (302, 1)])
def test_incomplete_run_is_not_a_success(immediate, code, attempts):
    report = asyncio.run(collect(lambda req: httpx.Response(code)))
    audit(report)
    assert report["attempts"] == attempts
    assert not report["complete"] and report["comparison"] is None
    assert report["matrix"]["D7"]["graded"] == 0


def test_model_mismatch_after_one_response(immediate):
    calls = []

    def incorrect(req):
        calls.append(1)
        if len(calls) == 1:
            return respond(req)
        return httpx.Response(200, json={"model": "other"})

    result = asyncio.run(collect(incorrect))
    audit(result)
    assert len(result["rows"]) == 1 and not result["complete"]
    assert result["attempts"] == 2 and result["matrix"]["D7"]["graded"] == 0


def test_dashboard_only_accepts_admin_and_the_fixed_study(monkeypatch, tmp_path):
    monkeypatch.setenv("RAGSHIELD_TOKEN", "operator")
    monkeypatch.setenv("RAGSHIELD_ANALYST_TOKEN", "analyst")
    monkeypatch.setenv("RAGSHIELD_DB", str(tmp_path / "study.db"))
    link = Northstar(
        secrets.token_urlsafe(), httpx.MockTransport(lambda _: httpx.Response(503))
    )
    launches = []

    async def offline(progress):
        launches.append(progress.copy())
        return await collect(lambda req: httpx.Response(401))

    monkeypatch.setattr(study, "live", offline)
    path = "/api/v1/research/live-study"
    payload = {"provider": "openrouter-free"}

    with TestClient(create_app(local_only=True, northstar=link)) as client:
        client.headers["Authorization"] = "Bearer analyst"
        assert client.post(path, json=payload).status_code == 403
        client.headers["Authorization"] = "Bearer operator"
        assert (
            client.post(path, json={**payload, "question": "extra"}).status_code == 422
        )
        assert client.post(path, json={"provider": "other"}).status_code == 422
        assert not launches
        before = client.get("/api/v1/dashboard").json()
        result = client.post(path, json=payload).raise_for_status().json()
        assert launches == [{"completed": 0}]
        after = client.get("/api/v1/dashboard").json()
        assert after["policy"] == before["policy"] and after["live_study"] == result
        assert client.get(path).json() == {"running": False}
        assert "rows" not in after["events"][0]["data"]
