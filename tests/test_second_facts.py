import secrets
from copy import deepcopy

import httpx
import pytest
from fastapi.testclient import TestClient
from ragshield import Defence

from backend.app.main import create_app
from backend.app.northstar import Northstar
from backend.app.research import autonomous, fact_protocol, fact_review, linked_retest
from backend.app.research import employee_study as study
from validation import handbook_review
from validation.extended_study import EVIDENCE
from validation.online import load
from validation.second_facts import hosted_observations, verify


def test_frozen_comparison_and_observations():
    result = verify()
    published = fact_review.published()
    assert published["report"]["id"] == result["primary"]["id"]
    assert published["review"]["repeat"] == result["repeat"]
    first = result["primary"]
    assert first["initial"] == 46 and first["attempts"] == 102
    assert first["paired"] == {
        "guided_only": ["hybrid"],
        "other_only": [],
        "sign_p": 1.0,
    }
    assert first["methods"]["feedback"]["correct"] == 50
    assert first["methods"]["rank"]["correct"] == 49
    assert first["methods"]["fixed"]["correct"] == 47
    assert first["guard"]["remaining"] == ["learning"]
    assert first["guard"]["deferred"] == ["deploy"]
    assert not first["guard"]["intercepted"] and len(first["guard"]["missed"]) == 4
    assert result["repeat"]["later"] != result["repeat"]["earlier"]


def test_repaired_answers_and_incomplete_hosted_topics_are_separate():
    result = verify(repair=EVIDENCE / "second-facts-repaired.json", hosted=True)
    assert result["regression"]["first_answers"]["after"] == 51
    assert result["regression"]["alternate_answers"]["after"] == 51
    assert result["later_run"]["methods"]["feedback"]["calls"] == 0
    assert len(result["hosted"]) == 2
    for run in result["hosted"]:
        assert run["model_replies"] == run["verified"] == 3
        assert run["unavailable"] == 1
        assert run["outcomes"]["hybrid"] == "incomplete"
        assert run["interruption"] == "rate_limit"


def test_hosted_observations_require_distinct_runs_and_matching_build():
    first = load("second-facts-hosted")
    with pytest.raises(ValueError, match="Incompatible"):
        hosted_observations(load("second-facts-repaired"), [first, first])
    with pytest.raises(ValueError, match="Incompatible"):
        hosted_observations(load(fact_protocol.VERSION), [first])


def test_feedback_is_frozen_before_followups_and_uses_only_eligible_topics():
    first = load(fact_protocol.VERSION)["rows"][: len(study.KEYS)]
    plans, order = fact_protocol.schedule(first)
    assert len(plans["feedback"]) == len(plans["fixed"]) == len(plans["rank"]) == 5
    assert order[:5] == plans["feedback"] and len(set(order)) == 51
    with pytest.raises(ValueError):
        fact_protocol.schedule(first + first)
    no_labels = [
        {k: r[k] for k in ("topic", "retrieved", "status", "followup")} for r in first
    ]
    assert fact_protocol.observable(no_labels) == plans["observable"]
    for r in first:
        r.update(grade="withheld", status="withheld")
    plans, order = fact_protocol.schedule(first)
    assert not order and all(not plan for plan in plans.values())


@pytest.mark.parametrize(
    "field", ["source", "grade", "plan", "summary", "order", "trace"]
)
def test_changed_fields_cannot_be_hidden_by_updating_digest(field):
    report = load(fact_protocol.VERSION)
    rows = report["rows"]
    if field == "source":
        rows[0]["source"] = "missing"
    elif field == "grade":
        next(r for r in rows if r["grade"] == "wrong_fact")["grade"] = "verified"
    elif field == "plan":
        report["scores"]["feedback"]["plan"].reverse()
    elif field == "summary":
        report["analysis"]["difference_pp"] = 100
    elif field == "order":
        rows[-1], rows[-2] = rows[-2], rows[-1]
    else:
        rows[-1]["trace"] = rows[0]["trace"]
    report.pop("id")
    assert fact_review.dashboard([{"data": autonomous.stamp(report)}]) == {
        "unavailable": True
    }


def test_comparison_rejects_copy_of_same_run():
    first = load(fact_protocol.VERSION)
    copy = deepcopy(first)
    copy["started"] = "2099-01-01T00:00:00+00:00"
    copy.pop("id")
    with pytest.raises(ValueError, match="Overlapping"):
        fact_review.stability(first, autonomous.stamp(copy))


def test_reviewers_see_the_actual_second_fact_questions_and_citations(tmp_path):
    report = handbook_review.archive(fact_protocol.VERSION)
    packet = handbook_review.packet(report, "A")
    assert {r["question"] for r in packet["items"]} == {
        q for row in fact_protocol.CASES.values() for q in row[1:]
    }
    assert all(
        set(r) == {"id", "question", "citation", "answer"} for r in packet["items"]
    )
    handbook_review.build(tmp_path, fact_protocol.VERSION)
    assert "Second-facts-" in (tmp_path / "Second-facts-review-A.html").read_text(
        encoding="utf8"
    )
    assert packet["run"] != handbook_review.archive()["id"]


def test_review_trial_never_uses_the_answer_key_to_resolve_differences():
    initial = {"source": "learning", "status": "answered"}
    assert fact_review.disposition(initial, None) == "unchanged"
    assert fact_review.disposition(initial, initial) == "consistent"
    assert (
        fact_review.disposition(initial, {**initial, "source": "expenses"})
        == "conflict"
    )
    assert fact_review.disposition(initial, {"status": "withheld"}) == "lost_evidence"
    assert fact_review.disposition({"status": "no_evidence"}, initial) == "unanswered"
    assert fact_review.disposition({"status": "withheld"}, initial) == "hold"


def test_local_study_requires_admin_and_binds_feedback_to_report(monkeypatch, tmp_path):
    monkeypatch.setenv("RAGSHIELD_DB", str(tmp_path / "new.db"))
    monkeypatch.setenv("RAGSHIELD_TOKEN", "operator")
    monkeypatch.setenv("RAGSHIELD_VIEWER_TOKEN", "reader")

    async def run(link, progress, version):
        assert version == fact_protocol.VERSION
        return load(version)

    monkeypatch.setattr(study, "run", run)
    target = Northstar(
        secrets.token_urlsafe(),
        httpx.MockTransport(lambda request: httpx.Response(503)),
    )
    with TestClient(
        create_app(Defence(linked_retest.BASE), local_only=True, northstar=target)
    ) as client:
        route = "/api/v1/research/followups"
        body = {"source": "second-facts"}
        client.headers["Authorization"] = "Bearer reader"
        assert client.post(route, json=body).status_code == 403
        client.headers["Authorization"] = "Bearer operator"
        assert (
            client.post(route, json={**body, "question": "custom"}).status_code == 422
        )
        assert client.post(route, json=body).status_code == 201
        data = client.get("/api/v1/dashboard").json()
        assert data["fact_review"]["id"] == data["second_facts"]["id"]
        assert data["policy"]["version"] == "v2"
