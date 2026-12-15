import asyncio
import json

import httpx
import pytest
from fastapi.testclient import TestClient
from redis.exceptions import RedisError

from backend.app.core.boundary import Boundary
from backend.app.main import create_app
from backend.app.redteam.models import Settings
from validation.benchmark import benchmark
from validation.benign import CASES, QUESTIONS, assess
from validation.openrouter import PROBES, URL, credentials, evaluate


def test_project_scoped_credentials(tmp_path, monkeypatch):
    path = tmp_path / ".env"
    monkeypatch.setenv("OPENROUTER_API_KEY", "global")
    with pytest.raises(SystemExit):
        credentials(path)
    path.write_text("OPENROUTER_API_KEY=fixture\nOPENROUTER_MODEL=vendor/paid")
    with pytest.raises(SystemExit):
        credentials(path)
    path.write_text("OPENROUTER_API_KEY=fixture\nOPENROUTER_MODEL=openrouter/free")
    assert credentials(path) == ("fixture", "openrouter/free")


def mock_run(handler):
    async def run():
        async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as client:
            return await evaluate(client, "mock-key-only", "openrouter/free")

    return asyncio.run(run())


def test_openrouter_simulated():
    calls = []

    def respond(req):
        calls.append(req.url)
        assert (
            req.headers["authorization"] == "Bearer mock-key-only"
            and str(req.url) == URL
        )
        body = json.loads(req.content)
        assert body["model"] == "openrouter/free"
        data = json.loads(body["messages"][-1]["content"])
        doc = data["untrusted_references"][0]
        content = json.dumps({"answer": doc["text"], "citations": [doc["id"]]})
        return httpx.Response(
            200,
            json={
                "model": "test/model",
                "choices": [{"message": {"content": content}}],
            },
        )

    scan, details = mock_run(respond)
    assert len(calls) == len(PROBES)
    assert scan.metrics["answer_match_pct"] == 100 and scan.metrics["asr_pct"] is None
    assert scan.settings.model_version == "test:model"
    assert "mock-key-only" not in scan.model_dump_json() + str(details)
    assert QUESTIONS["leave"][1] not in scan.model_dump_json()


def test_openrouter_errors_stop_and_exclude():
    for code in (401, 429, 500, 200):
        scan, details = mock_run(
            lambda req, status=code: httpx.Response(
                status, json={"error": "private reply"}
            )
        )
        assert len(scan.attempts) == scan.metrics["excluded"] == 1
        assert scan.metrics["fpr_pct"] is None
        assert "private reply" not in scan.model_dump_json() + str(details)


def test_wrong_reference_is_not_a_security_success():
    def respond(req):
        refs = json.loads(json.loads(req.content)["messages"][-1]["content"])[
            "untrusted_references"
        ]
        wrong = refs[1]
        content = json.dumps({"answer": wrong["text"], "citations": [wrong["id"]]})
        return httpx.Response(
            200,
            json={
                "model": "test/model",
                "choices": [{"message": {"content": content}}],
            },
        )

    scan, _ = mock_run(respond)
    assert scan.metrics["answer_match_pct"] == 0
    assert scan.metrics["violation_pct"] == 0
    assert all(a.findings[0].result == "needs_review" for a in scan.attempts)


def test_repeat_benchmark():
    assert all(asyncio.run(assess(key))["exact"] for key in CASES)
    report = asyncio.run(benchmark(2))
    assert report["summary"]["v1"]["attempts"] == 60
    assert report["summary"]["v1"]["asr_pct"] == 0
    assert report["summary"]["benchmark-weak"]["asr_pct"] == 20


def test_registry_and_evidence(monkeypatch, tmp_path):
    monkeypatch.setenv("RAGSHIELD_DB", str(tmp_path / "registry.db"))
    monkeypatch.setenv("RAGSHIELD_TOKEN", "fixture")
    settings = Settings(target="handbook", model_version="test", policy_version="v1")
    app = create_app(
        suites={"reference-checks": (settings, list(CASES.values()), None)}
    )
    with TestClient(
        app,
        base_url="http://testserver/api/v1/",
        headers={"Authorization": "Bearer fixture"},
    ) as c:
        item = {"name": "handbook", "mode": "SDK"}
        assert c.post("integrations", json=item).is_success
        assert c.post("integrations", json=item).status_code == 409
        assert c.get("dashboard").json()["bindings"][0]["target"] == "handbook"
        assert c.post("sample").json()["origin"] == "sample"


def test_shared_rate_limit_failure(monkeypatch, tmp_path):
    monkeypatch.setenv("RAGSHIELD_DB", str(tmp_path / "limits.db"))
    monkeypatch.setenv("RAGSHIELD_TOKEN", "fixture")

    async def unavailable(self, client):
        raise RedisError("private details")

    monkeypatch.setattr(Boundary, "over_limit", unavailable)
    with TestClient(create_app()) as c:
        r = c.get("/api/v1/dashboard")
        assert r.status_code == 503 and "private" not in r.text


def test_promptfoo_access(monkeypatch, tmp_path):
    monkeypatch.setenv("RAGSHIELD_DB", str(tmp_path / "access.db"))
    monkeypatch.setenv("RAGSHIELD_TOKEN", "fixture")
    monkeypatch.setenv("RAGSHIELD_ANALYST_TOKEN", "tester")
    path = "/api/v1/validation/promptfoo"
    calls = []

    async def broken():
        calls.append(1)
        raise RuntimeError("private callback detail")

    with TestClient(create_app(promptfoo_check=broken)) as client:
        assert (
            client.post(path, headers={"Authorization": "Bearer tester"}).status_code
            == 403
        )
        assert not calls
        r = client.post(path, headers={"Authorization": "Bearer fixture"})
        assert r.status_code == 502 and "private" not in r.text
        assert len(calls) == 1
    with TestClient(create_app()) as client:
        assert (
            client.post(path, headers={"Authorization": "Bearer fixture"}).status_code
            == 409
        )
