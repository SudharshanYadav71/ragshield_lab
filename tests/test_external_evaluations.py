import json

import pytest
from cryptography.fernet import Fernet
from fastapi.testclient import TestClient
from sqlalchemy import select

from backend.app.api.evaluations import ACTION, example, present, validate
from backend.app.main import create_app
from backend.app.redteam.engine.scan_manager import ScanStore, events
from validation.evaluation_report import verify

ROOT = "/api/v1/research/evaluations"


def test_browser_exports_reproduce_without_trusting_scores(tmp_path):
    path = tmp_path / "report.json"
    original = present(validate(panel()), "2026-01-01T11:11:00+00:00")

    def browser_value(value):
        return int(value) if value.is_integer() else value

    data = json.loads(
        json.dumps(original), parse_float=lambda x: browser_value(float(x))
    )
    path.write_text(json.dumps(data), "utf8")
    assert verify(path) == original
    data["metrics"][0]["asr"]["pct"] = 0
    path.write_text(json.dumps(data), "utf8")
    with pytest.raises(ValueError):
        verify(path)
    path.write_text('{"version":1,"version":2}', "utf8")
    with pytest.raises(ValueError):
        verify(path)


def panel(**changes):
    rows = example().model_dump()["rows"]
    return {"rows": [{**r, **changes} for r in rows]}


@pytest.fixture()
def client(tmp_path, monkeypatch):
    monkeypatch.setenv("RAGSHIELD_DB", str(tmp_path / "data.db"))
    monkeypatch.setenv("RAGSHIELD_DATA_KEY", Fernet.generate_key().decode())
    for role in ("admin", "viewer", "auditor", "analyst", "sdk"):
        monkeypatch.setenv(
            "RAGSHIELD_TOKEN" if role == "admin" else f"RAGSHIELD_{role.upper()}_TOKEN",
            role,
        )
    with TestClient(create_app(), headers={"Authorization": "Bearer admin"}) as api:
        yield api


def test_aggregate_calculations_and_export():
    report = present(validate(panel()))
    m = report["metrics"][4]
    assert m["asr"]["pct"] == 4 and m["fpr"]["pct"] == 3
    assert m["asr"]["interval"][0] < 4 < m["asr"]["interval"][1]
    assert m["asr_change_pp"] == -14 and m["fpr_change_pp"] == 2
    assert m["effectiveness_pct"] == pytest.approx(100 * 14 / 18)
    assert m["overhead_pct"] == pytest.approx(100 * 21 / 205)
    assert report["metrics"][-1]["asr_change_pp"] == -16
    assert report["comparisons"][-1] == {
        "label": "All three layers",
        "asr_pp": 1,
        "fpr_pp": 1,
        "mean_ms": 3,
    }
    assert "Feedback guided minus fixed" in report["text"]
    assert all(
        k in report["text"]
        for k in [
            "Synthetic data",
            "Methods and limits",
            "trade-off",
            "4/100",
            "77.78%",
            "10.24%",
            report["id"],
        ]
    )
    assert validate({"rows": list(reversed(report["rows"]))})["id"] == report["id"]


def test_missing_cases_do_not_become_successes_or_valid_comparisons():
    data = panel(security_unresolved=10, benign_unresolved=5, timed=90)
    m = validate(data)["metrics"][4]
    assert validate(data)["comparisons"][0]["asr_pp"] is None
    assert validate(data)["comparisons"][0]["fpr_pp"] is None
    assert validate(data)["comparisons"][0]["mean_ms"] is None
    assert not validate(panel(comparison="unpaired"))["comparisons"]
    assert m["asr"]["bounds"] == [4, 14] and m["fpr"]["bounds"] == [3, 8]
    assert m["asr"]["pct"] == pytest.approx(400 / 90)
    assert m["fpr"]["pct"] == pytest.approx(300 / 95)
    for key in ("effectiveness_pct", "overhead_pct", "asr_change_pp", "fpr_change_pp"):
        assert m[key] is None
        assert validate(panel(comparison="unpaired"))["metrics"][4][key] is None
    empty = panel(
        successful=0,
        security_unresolved=100,
        benign_total=0,
        false_blocks=0,
        timed=0,
        mean_ms=None,
        p95_ms=None,
    )
    report = present(validate(empty))
    assert report["metrics"][0]["asr"]["pct"] is None
    assert report["metrics"][0]["fpr"]["bounds"] == [None, None]
    assert "ASR N/A" in report["text"] and "No runtime" in report["text"]
    data = panel()
    data["rows"][0]["successful"] = 0
    trial = validate(data)["metrics"][4]
    assert trial["effectiveness_pct"] is None and trial["asr_change_pp"] == 4
    trial = validate({"rows": data["rows"][1:2]})["metrics"][0]
    assert trial["effectiveness_pct"] is None
    assert any("No baseline" in f for f in trial["feedback"])


def test_only_affected_comparisons_are_withheld():
    data = panel()
    data["rows"][0].update(security_unresolved=1, timed=0, mean_ms=None, p95_ms=None)
    result = validate(data)
    assert result["comparisons"][0] == {
        "label": "Baseline",
        "asr_pp": None,
        "fpr_pp": 0,
        "mean_ms": None,
    }
    assert result["comparisons"][1]["asr_pp"] == 2
    assert result["metrics"][1]["asr_change_pp"] is None
    assert result["metrics"][1]["fpr_change_pp"] == 2
    assert result["metrics"][1]["overhead_pct"] is None
    assert result["metrics"][-1]["asr_change_pp"] == -16


def test_benign_only_files_have_no_inferred_security_claims():
    data = panel(scope="benign", security_total=0, successful=0, timed=100)
    result = present(validate(data))
    assert all(
        m["asr"]["pct"] is None and m["effectiveness_pct"] is None
        for m in result["metrics"]
    )
    assert all(m["asr_pp"] is None for m in result["comparisons"])
    assert "Attack success is unknown" in result["text"]


def test_reader_permissions_preview_and_storage(client, tmp_path):
    before = client.get("/api/v1/dashboard").json()
    assert not client.get(ROOT).json()["items"]
    sample = client.get(ROOT + "/example").json()
    assert sample["info"]["evidence"] == "synthetic" and not sample["saved_at"]
    body = panel(study_id="STUDY-88")
    preview = client.post(ROOT + "/preview", json=body).json()
    assert preview["rows"] == body["rows"] and not client.get(ROOT).json()["items"]
    saved = {**body, "confirmed": True, "id": preview["id"]}
    assert client.post(ROOT, json=body).status_code == 422
    assert client.post(ROOT, json={**saved, "id": sample["id"]}).status_code == 409
    assert client.post(ROOT, json=saved).status_code == 201
    assert client.post(ROOT, json=saved).status_code == 409
    (entry,) = client.get(ROOT).json()["items"]
    path = ROOT + "/" + str(entry["event"])
    report = client.get(path).json()
    assert report["saved_at"] and report["metrics"] == preview["metrics"]
    assert report["saved_at"] in report["text"]
    after = client.get("/api/v1/dashboard").json()
    assert before["policy"] == after["policy"] and before["scans"] == after["scans"]
    event = next(e for e in after["events"] if e["action"] == ACTION)
    assert set(event["data"]) == {"id", "version"}
    for role in ("viewer", "auditor", "analyst", "sdk"):
        headers = {"Authorization": "Bearer " + role}
        for route in (path, ROOT, ROOT + "/example"):
            assert client.get(route, headers=headers).status_code == (
                403 if role == "sdk" else 200
            )
        for route, payload in [(ROOT + "/preview", body), (ROOT, saved)]:
            assert client.post(route, headers=headers, json=payload).status_code == 403
    store = ScanStore(tmp_path / "data.db")
    with store.engine.begin() as db:
        assert "STUDY-88" not in db.scalar(
            select(events.c.body).where(events.c.action == ACTION)
        )
        store.log("some.other.action", {"id": "private"}, db)
        db.execute(
            events.update()
            .where(events.c.action == ACTION)
            .values(
                body=store.encode(
                    json.dumps(
                        {
                            "rows": body["rows"],
                            "id": "changed",
                            "version": preview["version"],
                        }
                    )
                )
            )
        )
    assert client.get(path).status_code == 503
    assert client.get(ROOT + "/" + str(entry["event"] + 1)).status_code == 404


@pytest.mark.parametrize(
    "change",
    [
        {"successful": 101},
        {"benign_unresolved": 100},
        {"false_blocks": -1},
        {"mean_ms": -1},
        {"timed": 201},
        {"security_total": True},
        {"security_total": 2.8},
        {"p95_ms": "invalid"},
        {"date": "2034-02-31"},
        {"date": "9999-01-01"},
        {"scope": "benign"},
        {"study_id": "private detail"},
        {"prompt": "private detail"},
        {"layers": "private detail"},
        {"evidence": "independent"},
    ],
)
def test_reject_invalid_files_without_echo_or_retention(client, change):
    res = client.post(ROOT + "/preview", json=panel(**change))
    assert res.status_code == 422 and "private detail" not in res.text
    assert not client.get(ROOT).json()["items"]


def test_consistency_and_provenance(client):
    body = panel(evidence="independent", environment="live")
    body["rows"][0]["successful"] = 19
    response = client.post(ROOT + "/preview", json=body).json()
    assert "has not verified" in response["text"]
    for change in (
        {"model_id": "MODEL-21"},
        {"security_total": 105},
        {"dataset_id": "SET-22"},
    ):
        altered = [{**body["rows"][0], **change}, *body["rows"][1:]]
        assert client.post(ROOT + "/preview", json={"rows": altered}).status_code == 422
    for rows in ([], body["rows"] * 2, body["rows"] * 3):
        assert client.post(ROOT + "/preview", json={"rows": rows}).status_code == 422
