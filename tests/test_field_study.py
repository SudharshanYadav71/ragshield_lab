import asyncio
import json

import httpx
import pytest

from backend.app.northstar import Northstar
from validation import field_study, service_samples, traffic_counts
from validation.online import load
from validation.pairs_review import comparison_report, shift_report


def test_separate_employee_wording_pilot_and_repaired_repeat():
    result = shift_report()
    before = result["before"]
    assert before["topics"] == 24 and before["initial_correct"] == 19
    assert before["methods"]["feedback"]["correct"] == 21
    assert before["methods"]["rank"]["correct"] == 21
    assert before["paired"]["sign_p"] is None
    assert before["overlap"] == 5 and before["unique_followups"] == 24
    assert result["repeat"] == 24 and result["gained"] == 5 and result["lost"] == 0
    run = load("shift-observed")
    with pytest.raises(ValueError):
        field_study.audit(run)
    window = load("shift-provider")
    assert window["revision"] == run["original"]["revision"]
    summary = service_samples.verify(window)
    assert (summary["verified"], summary["local_verified"], summary["within_10s"]) == (
        9,
        2,
        8,
    )


def test_per_topic_comparison_is_reproducible():
    report = load("field-observed")
    result = field_study.audit(report)
    assert result["initial_correct"] == 12 and result["topics"] == 36
    assert result["overlap"] == 4
    assert result["paired"]["sign_p"] == 0.125
    assert [
        result["methods"][k]["correct"]
        for k in ("feedback", "rank", "fixed", "earlier")
    ] == [20, 16, 14, 12]
    assert all(x["calls"] == 8 for x in result["methods"].values())
    assert load("field-selection")["plans"] == report["plans"]
    report["plans"]["feedback"].reverse()
    with pytest.raises(ValueError):
        field_study.audit(report)


def test_blind_allocation_excludes_holds_and_assigns_equal_priority_weights():
    first = {
        k: {"topic": k, "status": "answered", "grade": "verified", "retrieved": [k]}
        for k in field_study.KEYS
    }
    assert all(not v for v in field_study.assign(first)[1].values())
    k = field_study.KEYS[0]
    first[k].update(grade="withheld", status="withheld")
    first[field_study.KEYS[1]].update(grade="missing")
    eligible, plans, priorities = field_study.assign(first)
    assert k not in eligible and all(len(v) == 1 and k not in v for v in plans.values())
    assert sum(
        field_study.marginal(priorities["rank"], 1, key) for key in eligible
    ) == pytest.approx(1)


def test_sample_excludes_local_recovery():
    rows = [
        {"result": "pass", "ms": 15555, "local": None},
        {"result": "provider_timeout", "ms": 20000, "local": "pass"},
        {"result": "missed", "ms": None, "local": None},
    ]
    s = service_samples.summary(rows, 4)
    assert not s["complete"] and s["verified"] == 1 and s["within_10s"] == 0
    assert s["longest_unverified_streak"] == 2 and s["local_verified"] == 1


def test_offline_review_counts_only():
    group = {
        "both_correct": 5,
        "feedback_only": 2,
        "retrieval_only": 1,
        "both_incorrect": 2,
        "initial_correct": 5,
        "feedback_followups": 2,
        "retrieval_followups": 2,
    }
    data = {"answer": group.copy(), "decline": group.copy()}
    assert traffic_counts.analyze(data)["difference_pp"] == 10
    for key, value in [
        ("text", "unknown"),
        ("feedback_only", True),
        ("retrieval_followups", 0),
        ("both_correct", -1),
    ]:
        with pytest.raises(ValueError):
            traffic_counts.analyze({**data, "decline": {**group, key: value}})
    with pytest.raises(ValueError):
        json.loads('{"answer":1,"answer":2}', object_pairs_hook=traffic_counts.unique)


def test_only_process_counts_reach_operations():
    data = {
        "provider_observations": {
            "attempts": 4,
            "selected": 2,
            "abstained": 1,
            "unavailable": 1,
            "paused": 0,
        },
        "interactive_provider": {"state": "cooldown", "other": "extra"},
        "user": "private",
    }

    def handler(req):
        assert req.url.path == "/api/status" and "authorization" not in req.headers
        return httpx.Response(200, json=data)

    adapter = Northstar("x" * 32, transport=httpx.MockTransport(handler))
    assert asyncio.run(adapter.provider_observations()) == {
        **data["provider_observations"],
        "state": "cooldown",
    }
    data["provider_observations"]["attempts"] = 6
    assert asyncio.run(adapter.provider_observations()) == {"state": "unknown"}


def test_completed_comparisons_and_unaltered_telemetry():
    dashboard = comparison_report()
    assert dashboard["transfer"]["size"] == 16
    assert dashboard["sample"]["planned"] == 11
    report = load("service-samples")
    assert service_samples.verify(report)["complete"]
    report["samples"][1]["actual_s"] = 0.0
    report.pop("id")
    with pytest.raises(ValueError):
        service_samples.verify(field_study.stamp(report))
