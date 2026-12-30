import secrets

import httpx
import pytest
from fastapi.testclient import TestClient
from ragshield import Defence

from backend.app.main import create_app
from backend.app.northstar import Northstar
from backend.app.research import linked_retest
from backend.app.research.autonomous import stamp
from validation import holiday_live
from validation import two_details as study
from validation.online import load


def test_original_and_repeated_results_are_separate():
    first = load("two-details")
    replay = load("two-details-repeat")
    a = study.present(first, load("two-details.selection"))
    b = study.present(replay, load("two-details-repeat.selection"))
    assert first["selection"]["revision"] != replay["selection"]["revision"]
    assert a["full"]["initial"] == 44 and b["full"]["initial"] == 51
    assert (a["ranges"], a["followups"], b["ranges"], b["followups"]) == (
        70,
        23,
        72,
        21,
    )
    assert [
        a["full"]["methods"][k]["correct"]
        for k in ("feedback", "retrieval", "fixed", "reference")
    ] == [47, 46, 44, 50]
    assert a["full"]["paired"]["sign_p"] == 1
    assert b["full"]["paired"]["sign_p"] is None
    assert a["full"]["methods"]["feedback"]["losses"] == ["time_help"]
    assert a["preview"]["methods"]["feedback"]["correct"] == 12
    assert all(m["calls"] == 12 for m in a["full"]["methods"].values())
    assert any(x["outcome"] and not x["initial"] for x in a["examples"])


def test_main_selectors_do_not_use_grades_or_expected_facts(monkeypatch):
    run = load("two-details")
    first = run["selection"]["first"]
    original = study.choose(first, False)
    for row in first.values():
        row["grade"] = "unavailable"
    for entry in study.book.BOOK.values():
        monkeypatch.setitem(entry, "fact", "not available")
    changed = study.choose(first, False)
    for method in ("feedback", "retrieval"):
        assert changed[method] == original[method]
    assert original["reference"] != changed["reference"]


def test_no_withheld_followup_and_no_question_generated_from_model_text():
    first = load("two-details")["selection"]["first"]
    key = study.TOPICS[0]
    first[key]["status"] = "withheld"
    plans, prompts = study.plan(first)
    assert key not in prompts and all(
        key not in p for view in plans.values() for p in view.values()
    )
    for key, text in prompts.items():
        a, b = study.questions(key, True)
        assert text in {
            f"{a} Also, {b[0].lower()}{b[1:]}",
            f"{b} Also, {a[0].lower()}{a[1:]}",
        }


@pytest.mark.parametrize("change", ["plan", "question", "range", "trace", "missing"])
def test_rechecks_plan_source_and_results_even_if_restamped(change):
    run = load("two-details")
    selection = run["selection"]
    second = run["second"]
    row = next(x for x in second.values() if x["range"])
    if change == "plan":
        selection["choices"]["full"]["feedback"].reverse()
        selection.pop("id")
        run["selection"] = stamp(selection)
    if change == "question":
        row["question_id"] = "0" * 64
    if change == "range":
        row["range"]["first"] = 0
    if change == "trace":
        row["trace"] = next(iter(selection["first"].values()))["trace"]
    if change == "missing":
        second.pop(row["topic"])
    run.pop("id")
    with pytest.raises(ValueError):
        study.audit(stamp(run))


def test_live_scope_and_proof_are_bound_to_specific_source():
    run = load("two-details-live")
    assert run["version"] == "public-model-v2"
    assert run["revision"] == load("two-details-repeat")["selection"]["revision"]
    assert holiday_live.verify(run) == ["verified"] * 3
    run["rows"][0]["range"]["last"] += 1
    run.pop("id")
    with pytest.raises(ValueError):
        holiday_live.verify(stamp(run))


def test_dashboard_run_permissions_and_recorded_selection(monkeypatch, tmp_path):
    monkeypatch.setenv("RAGSHIELD_DB", str(tmp_path / "demo.db"))
    monkeypatch.setenv("RAGSHIELD_TOKEN", "operator")
    monkeypatch.setenv("RAGSHIELD_VIEWER_TOKEN", "reader")
    target = Northstar(
        secrets.token_urlsafe(),
        httpx.MockTransport(lambda request: httpx.Response(503)),
    )
    repeated = load("two-details-repeat")

    async def observe(link, progress, checkpoint):
        checkpoint(repeated["selection"])
        return repeated

    monkeypatch.setattr(study, "observe", observe)
    with TestClient(
        create_app(Defence(linked_retest.BASE), local_only=True, northstar=target)
    ) as client:
        route = "/api/v1/research/followups"
        body = {"source": "two-details"}
        client.headers["Authorization"] = "Bearer reader"
        assert client.post(route, json=body).status_code == 403
        client.headers["Authorization"] = "Bearer operator"
        assert client.post(route, json={**body, "question": "extra"}).status_code == 422
        assert client.post(route, json=body).status_code == 201
        data = client.get("/api/v1/dashboard").json()
        assert data["two_details"]["id"] == repeated["id"]
        assert data["workplace_pairs"]["two_details"]["full"]["initial"] == 44
        assert data["policy"]["version"] == "v2"
