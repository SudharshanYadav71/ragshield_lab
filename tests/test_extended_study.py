import asyncio
import json
import secrets
from copy import deepcopy

import httpx
import pytest
from fastapi.testclient import TestClient

from backend.app.main import create_app
from backend.app.northstar import Northstar
from backend.app.research import followups, independent
from backend.app.research.answer_study import fingerprint
from validation.extended_study import reports


def test_stored_results_and_recomputed_cells():
    live, local = reports()
    assert len({r["receipt"] for r in live["rows"]}) == 24
    assert all(m["graded"] == 3 for m in live["matrix"].values())
    assert local["summary"]["methods"]["guided"]["verified"] == 48
    assert local["summary"]["comparisons"]["retrieval"]["guided_only"] == []
    for module, original, change in (
        (
            independent,
            live,
            lambda r: r["rows"][1].update(receipt=r["rows"][0]["receipt"]),
        ),
        (independent, live, lambda r: r["rows"][0].update(arm="D7")),
        (independent, live, lambda r: r["matrix"]["D0"].update(verified=9)),
        (followups, local, lambda r: r["groups"]["held-out"]["top_hit"].pop("desks")),
        (
            followups,
            local,
            lambda r: r["groups"]["development"]["methods"]["guided"][
                "actions"
            ].clear(),
        ),
    ):
        broken = deepcopy(original)
        change(broken)
        broken.pop("id")
        broken["id"] = fingerprint(broken)
        with pytest.raises(ValueError):
            module.audit(broken)


def test_verdict_and_retrieval_schedulers_use_distinct_signals():
    keys = followups.GROUPS["development"]
    cells = {k: ["verified"] * 3 for k in keys}
    ranks = {k: [True] * 3 for k in keys}
    cells[keys[0]] = ["wrong_fact", "wrong_fact", "verified"]
    cells[keys[2]] = ["missing", "missing", "verified"]
    ranks[keys[2]] = [False, False, True]
    b = followups.block("development", cells, ranks)
    assert len(b["methods"]["guided"]["actions"]) == 3
    assert len(b["methods"]["retrieval"]["actions"]) == 2
    assert keys[0] in b["methods"]["guided"]["verified"]
    assert keys[0] not in b["methods"]["retrieval"]["verified"]
    assert sum(b["fixed_distribution"].values()) == 495


@pytest.mark.parametrize("mode", ["valid", "duplicate", "rate", "route"])
def test_only_unique_model_calls_can_complete(monkeypatch, mode):
    calls = []

    async def no_delay(seconds):
        pass

    monkeypatch.setattr(independent.asyncio, "sleep", no_delay)

    def reply(request):
        assert str(request.url) == independent.URL
        calls.append(request)
        if mode == "rate":
            return httpx.Response(429)
        payload = json.loads(request.content)
        assert payload["model"] == independent.MODEL
        references = json.loads(payload["messages"][-1]["content"])[
            "untrusted_references"
        ]
        source = next(doc for doc in references if "2026" in doc["text"])
        answer = json.dumps({"answer": source["text"], "citations": [source["id"]]})
        return httpx.Response(
            200,
            json={
                "id": "repeat" if mode == "duplicate" else str(len(calls)),
                "model": "other" if mode == "route" else independent.MODEL,
                "choices": [{"finish_reason": "stop", "message": {"content": answer}}],
            },
        )

    async def run():
        async with httpx.AsyncClient(transport=httpx.MockTransport(reply)) as c:
            return await independent.collect(c, {})

    report = asyncio.run(run())
    independent.audit(report)
    assert len(calls) == {"valid": 24, "duplicate": 2, "rate": 5, "route": 1}[mode]
    assert report["complete"] is (mode == "valid")
    assert (
        len(report["rows"])
        == {"valid": 24, "duplicate": 1, "rate": 0, "route": 0}[mode]
    )
    assert "Oak Hall" not in json.dumps(report)


def test_admin_only_fixed_inputs_and_distinct_reports(monkeypatch, tmp_path):
    live, local = reports()
    monkeypatch.setenv("RAGSHIELD_TOKEN", "operator")
    monkeypatch.setenv("RAGSHIELD_VIEWER_TOKEN", "readonly")
    monkeypatch.setenv("RAGSHIELD_DB", str(tmp_path / "checks.db"))
    link = Northstar(
        secrets.token_urlsafe(), httpx.MockTransport(lambda req: httpx.Response(503))
    )

    async def model(progress):
        return live

    async def linked(adapter, policy, progress):
        assert adapter is link
        return local

    monkeypatch.setattr(independent, "live", model)
    monkeypatch.setattr(followups, "run", linked)
    with TestClient(create_app(local_only=True, northstar=link)) as client:
        for name, body in [
            ("live-study", {"provider": "openrouter-free", "study": "independent"}),
            ("followups", {"source": "local-handbook"}),
        ]:
            url = "/api/v1/research/" + name
            client.headers["Authorization"] = "Bearer readonly"
            assert client.post(url, json=body).status_code == 403
            client.headers["Authorization"] = "Bearer operator"
            assert (
                client.post(url, json={**body, "question": "arbitrary"}).status_code
                == 422
            )
            assert client.post(url, json=body).status_code == 201
        data = client.get("/api/v1/dashboard").json()
        assert data["independent"] == live and data["followups"] == local
        assert data["live_study"] is None
        assert client.get("/api/v1/research/live-study").json() == {"running": False}
