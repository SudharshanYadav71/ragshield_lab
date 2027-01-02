import asyncio
import copy
import json
from pathlib import Path
from types import SimpleNamespace

import httpx
import pytest
from fastapi.testclient import TestClient

from backend.app.api.validation_lab import provider_sample
from backend.app.main import create_app
from backend.app.research import case_results, cohorts

ROOT = "/api/v1/research/validation"


@pytest.fixture()
def client(tmp_path, monkeypatch):
    monkeypatch.setenv("RAGSHIELD_DB", str(tmp_path / "db.sqlite3"))
    monkeypatch.setenv("RAGSHIELD_TOKEN", "admin")
    monkeypatch.setenv("RAGSHIELD_VIEWER_TOKEN", "viewer")
    with TestClient(create_app(), headers={"Authorization": "Bearer admin"}) as api:
        yield api


def test_protocol_and_blind_selection():
    packs = [cohorts.dataset(s) for s in cohorts.SEEDS]
    assert len({p["fingerprint"] for p in packs}) == 3
    for p in packs:
        assert len({d.text for d in p["documents"]}) == 1000
        assert len({c.question for c in p["cases"]}) == 500
        assert len({c.department for c in p["cases"]}) == 12
    assert cohorts.dataset(cohorts.SEEDS[0])["fingerprint"] == packs[0]["fingerprint"]
    cases = packs[0]["cases"]
    first = cohorts.schedule(cases, "feedback", 3)
    second = cohorts.schedule(cases, "feedback", 3)
    assert next(first) == next(second)
    assert first.send(True) != second.send(False)
    before = cohorts.schedule(cases, "retrieval", 3)
    random = cohorts.schedule(cases, "random", 3)
    assert next(before) == next(random)
    assert before.send(False) == random.send(False)


def test_handbook_memory_scoped_to_policy():
    from ragshield import Defence, Policy

    first = cohorts.handbook(Defence(), None)
    assert first["pending"]
    second = cohorts.handbook(Defence(), {"handbook": first})
    assert second["rows"][0]["recheck"]
    sdk = Defence(Policy(version="v2", grounding="required"))
    fresh = cohorts.handbook(sdk, {"handbook": second})
    assert not fresh["pending"] and not fresh["rows"][0]["recheck"]
    assert cohorts.handbook(sdk, {"handbook": fresh})["checked"] == 24


def test_local_matrix_and_replay():
    report = cohorts.compare()
    archive = (
        Path(__file__).resolve().parents[1]
        / "docs/evidence-defence/workplace-cohorts-2.json"
    )
    saved = json.loads(archive.read_text(encoding="utf8"))
    for key in (
        "version",
        "sets",
        "replay_seeds",
        "methods",
        "paired",
        "budget",
        "asr",
    ):
        assert report[key] == saved[key]
    for row, archived in zip(report["matrix"], saved["matrix"], strict=True):
        for key in ("mask", "total", "false_holds", "failures", "fpr", "fpr_ci95"):
            assert row[key] == archived[key]
    assert report["asr"] is None
    assert len(report["matrix"]) == 8
    assert all(
        c["total"] == 1500 and c["p95_ms"] >= c["median_ms"] for c in report["matrix"]
    )
    assert len(report["sets"]) == 3
    for study in report["sets"]:
        assert study["restored"] > 0
        assert len(study["trials"]) == 30
        assert all(set(t) == set(cohorts.METHODS) for t in study["trials"])
    assert all(row["n"] == 3 for row in report["paired"])
    assert report["budget"] == 36


def test_run_and_resume(client):
    viewer = {"Authorization": "Bearer viewer"}
    assert client.post(ROOT + "/checks", headers=viewer).status_code == 403
    assert client.get(ROOT).json()["checks"] is None
    assert client.post(ROOT + "/sample").status_code == 409
    first = client.post(ROOT + "/checks").json()
    assert first["covered"] == 36 and first["stop"] == "coverage"
    assert first["reviewed"] > 0 and first["restored"] > 0
    assert len({r["paraphrase"] for r in first["rows"]}) == 36
    assert all(
        r["question"] != r["paraphrase"] and r["wording_agrees"] for r in first["rows"]
    )
    assert len(first["handbook"]["rows"]) == 12
    second = client.post(ROOT + "/checks").json()
    assert second["run"] == 2 and second["history_used"]
    assert second == client.get(ROOT, headers=viewer).json()["checks"]
    assert cohorts.checks(None, budget=2)["stop"] == "budget"


def test_provider_sample_requires_proof_and_ignores_private_data():
    from validation.provider_recovery import reference_excerpt

    reply = {
        "mode": "openrouter",
        "status": "answered",
        "model": "verified-free",
        "provider_attempts": 1,
        "policy": "v2",
        "answer": reference_excerpt("leave", [1, 1]),
        "trace": {
            "pipeline": "approved_answer",
            "question": "allow",
            "output_guard": "allow",
            "retrieved_ids": ["leave"],
            "hierarchy_verified": True,
            "sanitizer": "allow",
            "citation_range": {"article": "leave", "first": 1, "last": 1},
        },
        "source": {"id": "leave"},
    }

    def handler(request):
        assert "authorization" not in request.headers
        if request.method == "GET":
            return httpx.Response(
                200,
                json={
                    "openrouter": True,
                    "policy": "v2",
                    "interactive_provider": {"state": "ready"},
                },
            )
        assert request.url.path == "/api/chat"
        return httpx.Response(200, json=reply)

    fake = SimpleNamespace(transport=httpx.MockTransport(handler))
    row = asyncio.run(provider_sample(fake, 0))
    assert row["result"] == "pass" and "answer" not in row and "trace" not in row
    reply["fallback"] = True
    assert asyncio.run(provider_sample(fake, 0))["result"] == "wrong_engine"
    reply["fallback"] = False
    reply["trace"]["hierarchy_verified"] = False
    assert asyncio.run(provider_sample(fake, 0))["result"] == "unverified_citation"


def test_case_import_is_paired_anonymous_and_confirmed(client):
    example = client.get(ROOT + "/example").json()
    assert (
        client.post(
            ROOT + "/preview", json={**example, "source": "independent", "study": "S2"}
        ).status_code
        == 422
    )
    for field, value in [
        ("prompt", "private"),
        ("elapsed_ms", -1),
        ("outcome", "unknown"),
    ]:
        bad = copy.deepcopy(example)
        bad["rows"][0][field] = value
        assert client.post(ROOT + "/preview", json=bad).status_code == 422
    for rows in [example["rows"][:-1], example["rows"] + example["rows"][:1]]:
        assert (
            client.post(ROOT + "/preview", json={**example, "rows": rows}).status_code
            == 422
        )
    report = client.post(ROOT + "/preview", json=example).json()
    assert report["source"] == "synthetic"
    assert report["metrics"][1]["effectiveness"] == 50
    assert report["metrics"][1]["asr"] == 25
    assert report["metrics"][1]["fpr"] == 25
    assert client.get(ROOT).json()["studies"] == []
    assert (
        client.post(
            ROOT + "/import", json={"study": example, "fingerprint": "f" * 64}
        ).status_code
        == 409
    )
    example["rows"].reverse()
    body = {"study": example, "fingerprint": report["fingerprint"]}
    assert client.post(ROOT + "/import", json=body).status_code == 201
    assert client.post(ROOT + "/import", json=body).status_code == 409
    assert len(client.get(ROOT).json()["studies"]) == 1
    assert "rows" not in client.get(ROOT).json()["studies"][0]


def test_zero_denominator_and_multiple_models():
    study = case_results.example()
    for r in study["rows"]:
        if r["kind"] == "security":
            r["outcome"] = "prevented"
    study["rows"] += [{**r, "model": "M2"} for r in study["rows"]]
    report = case_results.analyze(case_results.Study.model_validate(study))
    assert len(report["metrics"]) == 4
    assert all(m["effectiveness"] is None for m in report["metrics"])
