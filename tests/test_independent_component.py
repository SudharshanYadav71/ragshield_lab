import json
import subprocess
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from backend.app.main import create_app
from backend.app.research.case_results import example

ROOT = "/api/v1/research/validation"
APP = Path(__file__).resolve().parents[1] / "independent_evaluation"


@pytest.fixture
def client(tmp_path, monkeypatch):
    monkeypatch.setenv("RAGSHIELD_DB", str(tmp_path / "lab.db"))
    monkeypatch.setenv("RAGSHIELD_TOKEN", "admin")
    monkeypatch.setenv("RAGSHIELD_VIEWER_TOKEN", "reader")
    with TestClient(create_app(), headers={"Authorization": "Bearer admin"}) as api:
        yield api


def paired():
    study = example()
    rows = [{**r, "strategy": s} for s in ("fixed", "feedback") for r in study["rows"]]
    for row in rows:
        if (
            row["strategy"] == "feedback"
            and row["mask"] == "111"
            and row["case_id"] == "C2"
        ):
            row["outcome"] = "violation"
    return {**study, "strategy": "paired", "rows": rows}


def test_pair_preview_confirmation_and_restart(client):
    data = paired()
    assert (
        client.post(
            ROOT + "/preview", json=data, headers={"Authorization": "Bearer reader"}
        ).status_code
        == 403
    )
    response = client.post(ROOT + "/preview", json=data)
    assert response.status_code == 200
    preview = response.json()
    assert preview["comparisons"][1]["security"] == {
        "fixed_only": 0,
        "feedback_only": 1,
        "both": 1,
        "neither": 2,
        "delta_pp": 25,
        "sign_p": 1,
    }
    assert preview["comparisons"][0]["security"]["sign_p"] is None
    assert preview["metrics"][1]["effectiveness"] == 50
    assert preview["metrics"][3]["effectiveness"] == 0
    assert preview["metrics"][3]["fpr"] == 25
    assert preview["metrics"][3]["layer_changes"] == []
    assert "feedback" in preview["feedback"].lower()
    assert not client.get(ROOT).json()["studies"]
    data["rows"].reverse()
    body = {"study": data, "fingerprint": preview["fingerprint"]}
    data["rows"][0]["elapsed_ms"] += 1
    assert client.post(ROOT + "/import", json=body).status_code == 409
    data["rows"][0]["elapsed_ms"] -= 1
    assert client.post(ROOT + "/import", json=body).status_code == 201
    assert client.post(ROOT + "/import", json=body).status_code == 409
    with TestClient(create_app(), headers={"Authorization": "Bearer reader"}) as reader:
        [report] = reader.get(ROOT).json()["studies"]
        assert report["comparisons"] == preview["comparisons"]
        assert "rows" not in report and "case_id" not in json.dumps(report)


def test_reject_unmatched_mixed_or_relabelled_results(client):
    data = paired()

    def invalid(body):
        assert client.post(ROOT + "/preview", json=body).status_code == 422

    invalid({**data, "rows": data["rows"][1:]})
    invalid({**data, "rows": data["rows"] + data["rows"][:1]})
    invalid({**data, "source": "independent"})
    invalid(
        {
            **data,
            "rows": [
                {**row, "case_id": "Z" + row["case_id"]}
                if row["strategy"] == "feedback"
                else row
                for row in data["rows"]
            ],
        }
    )
    invalid({**data, "rows": [r for r in data["rows"] if r["strategy"] == "fixed"]})
    invalid({**data, "rows": [{**r, "prompt": "unwanted"} for r in data["rows"]]})
    invalid({**data, "rows": [{**r, "elapsed_ms": True} for r in data["rows"]]})
    invalid({**data, "rows": [{**r, "elapsed_ms": 1e-320} for r in data["rows"]]})
    invalid({**data, "rows": [{**r, "outcome": "held"} for r in data["rows"]]})
    invalid({**data, "rows": [{**r, "source": "synthetic"} for r in data["rows"]]})
    invalid({**data, "strategy": "fixed"})
    invalid({**data, "study": "REAL1", "dataset": "PRACTICE1", "source": "independent"})


def test_actual_companion_output_matches_dashboard(client):
    # Run the separate app's CSV round trip, then deliver its JSON to a real test database.
    js = """import {demo, toCSV, parseInput, score} from './study.mjs';
    const study = parseInput(toCSV(demo()), 'csv');
    console.log(JSON.stringify({study,local:score(study)}));"""
    package = json.loads(
        subprocess.check_output(
            ["node", "--input-type=module", "-e", js], cwd=APP, timeout=20
        )
    )
    study = package["study"]
    preview = client.post(ROOT + "/preview", json=study)
    assert preview.status_code == 200
    report = preview.json()
    assert report["source"] == "synthetic" and len(report["metrics"]) == 16
    assert report["environment"] == "offline" and report["category"] == "mixed"
    assert report["protocol"] == "EXAMPLE1"
    assert (
        client.post(
            ROOT + "/preview", json={**study, "environment": "live"}
        ).status_code
        == 422
    )
    assert (
        client.post(ROOT + "/preview", json={**study, "protocol": None}).status_code
        == 422
    )
    revision = {**study, "protocol": "EXAMPLE2"}
    assert (
        client.post(
            ROOT + "/import",
            json={"study": revision, "fingerprint": report["fingerprint"]},
        ).status_code
        == 409
    )
    assert len(report["comparisons"]) == 8
    assert report["metrics"][7]["layer_changes"][0] == {
        "layer": "Sanitizer",
        "from_mask": "011",
        "newly_prevented": 3,
        "new_violations": 0,
        "new_false_holds": 1,
        "restored_answers": 0,
        "mean_delta_ms": 4,
    }
    assert "Sanitizer" in report["metrics"][7]["feedback"]
    assert sum(len(m.get("layer_changes", [])) for m in report["metrics"]) == 24
    for actual, expected in zip(
        report["metrics"], package["local"]["metrics"], strict=True
    ):
        for key in (
            "model",
            "mask",
            "strategy",
            "security",
            "benign",
            "violations",
            "false_positives",
            "asr",
            "fpr",
            "effectiveness",
            "overhead",
            "mean_ms",
            "p95_ms",
        ):
            assert actual[key] == expected[key]
    assert (
        client.post(
            ROOT + "/import",
            json={"study": study, "fingerprint": report["fingerprint"]},
        ).status_code
        == 201
    )
    assert client.get(ROOT).json()["studies"][0]["feedback"] == report["feedback"]
