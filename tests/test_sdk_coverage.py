import json
import secrets

import httpx
import pytest
from fastapi.testclient import TestClient
from ragshield import Defence

from backend.app.main import create_app
from backend.app.northstar import Northstar
from backend.app.research import coverage, coverage_quotes, overblocking
from backend.app.research import coverage_plan as plan


def load():
    return json.loads(coverage.ARCHIVE.read_text("utf8"))


def test_same_initial_choices_then_only_observed_results_change_priorities():
    def probe(key):
        return {0: (1,), 1: (1,)}.get(key, ())

    methods = {m: list(plan.schedule(m, 0, probe)) for m in plan.METHODS}
    for path in methods.values():
        assert path[:4] == list(range(4))
        assert len(set(path)) == len(path) == 8
    assert methods["fixed"] == list(range(8))
    assert methods["feedback"][4:6] == [4, 5]
    assert list(plan.schedule("feedback", 0, lambda i: (1,) if i == 2 else ()))[4] == 6
    assert coverage.repair("001", (1,)) == "011"
    assert coverage.contrast([0] * plan.N)["p"] == 1
    assert coverage.contrast([1] * 6 + [0] * (plan.N - 6))["p"] == 0.03125


def test_regenerate_and_compare_frozen_schedules():
    report = load()
    assert coverage.verify(report) == report["id"]
    shared, independent = (report["summary"][g] for g in plan.GROUPS)
    assert independent["paired"] is None
    for group in shared, independent:
        guided = group["methods"]["feedback"]
        assert guided["gaps"] == group["both"] + group["feedback_only"]
        assert guided["retested"] == guided["cleared"] > 0
        assert guided["new_holds"] == 0
        assert (
            group["eligible"] == guided["gaps"] + group["fixed_only"] + group["missed"]
        )
    assert (
        shared["paired"]["wins"] + shared["paired"]["losses"] + shared["paired"]["ties"]
        == plan.N
    )


@pytest.mark.parametrize("field", ["paths", "retests", "census", "matrix"])
def test_reject_edited_evidence_even_when_resummarized(field):
    report = load()
    row = report["rows"]["shared"][0]
    if field == "paths":
        row["paths"]["feedback"][-1] = 0
    elif field == "retests":
        row["retests"][next(iter(row["retests"]))] = "0111"
    elif field == "census":
        row["census"][0] = row["census"][0][:3] + "0"
    else:
        report["matrix"]["summary"]["000"]["uncited_held"] = 99
    with pytest.raises(ValueError):
        changed = coverage.assemble(report["started"], report["rows"], report["matrix"])
        coverage.verify(changed, rerun=False)
    assert coverage.display([{"data": report}]) == {"unavailable": True}


def test_protected_replay_uses_same_four_verified_public_answers(tmp_path, monkeypatch):
    replay = coverage_quotes.published()
    assert len(replay["cells"]) == 8
    for mask, topics in replay["cells"].items():
        assert set(topics) == {"hybrid", "learning", "travel", "leave"}
        assert all(coverage.encode(cell) == mask + "1" for cell in topics.values())
    report = json.loads(coverage_quotes.SAMPLE.read_text("utf8"))
    report["reports"][0]["rows"][1]["verified"] = False
    sample = tmp_path / "changed.json"
    sample.write_text(json.dumps(report), "utf8")
    monkeypatch.setattr(coverage_quotes, "SAMPLE", sample)
    assert coverage_quotes.published() is None


def test_coverage_is_readable_but_only_admin_can_run(tmp_path, monkeypatch):
    monkeypatch.setenv("RAGSHIELD_DB", str(tmp_path / "test.db"))
    monkeypatch.setenv("RAGSHIELD_TOKEN", "operator")
    monkeypatch.setenv("RAGSHIELD_VIEWER_TOKEN", "reader")
    monkeypatch.setenv("RAGSHIELD_SDK_TOKEN", "service")

    def offline(_):
        pytest.fail("The SDK comparison must stay offline")

    link = Northstar(secrets.token_urlsafe(), httpx.MockTransport(offline))
    app = create_app(Defence(overblocking.BASE), local_only=True, northstar=link)
    with TestClient(app) as api:
        read = "/api/v1/research/sdk-coverage"
        run = "/api/v1/research/followups"
        payload = {"source": "sdk-coverage"}
        api.headers["Authorization"] = "Bearer reader"
        first = api.get(read).json()
        assert first["archived"] and first["report"] == load()
        assert first["protected_replay"]["source"] == coverage_quotes.SAMPLE_ID
        assert api.post(run, json=payload).status_code == 403
        api.headers["Authorization"] = "Bearer operator"
        assert api.post(run, json={**payload, "seed": 1}).status_code == 422
        monkeypatch.setattr(coverage, "collect", dict)
        assert api.post(run, json=payload).status_code == 503
        assert api.get(read).json()["archived"]
        monkeypatch.setattr(coverage, "collect", load)
        assert api.post(run, json=payload).status_code == 201
        latest = api.get(read).json()
        assert not latest["archived"] and latest["report"] == load()
        assert api.get("/api/v1/defence/policy").json()["version"] == "v2"
