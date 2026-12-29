import json

import pytest

from validation import holiday_live
from validation import pairs_review as review
from validation import workplace_pairs as pairs
from validation.handbook_review import item_id
from validation.online import load


def test_annual_entitlement_and_protected_evidence():
    run = load("holiday-retest")
    result = pairs.audit(run)
    assert result["methods"]["initial"]["correct"] == 36
    assert result["methods"]["feedback"]["calls"] == 0
    row = next(r for r in run["rows"] if r["case"] == "holidays-inside")
    assert "2 floating holidays" in review.decision(row)["excerpt"]
    for name in ("holiday-live", "holiday-live-repeat"):
        observed = load(name)
        assert holiday_live.verify(observed) == ["verified"] * 3
        assert all(
            r["mode"] == "openrouter" and not r["fallback"] for r in observed["rows"]
        )


@pytest.mark.parametrize(
    "key,value",
    [
        ("fallback", True),
        ("model", "extractive-v1"),
        ("guard", "review"),
        ("retrieved", []),
        ("mode", "local"),
        ("topic", "leave"),
        ("pipeline", "withheld"),
    ],
)
def test_strict_comparison_rechecks_fields_after_restamping(key, value):
    run = load("holiday-live")
    run["rows"][0][key] = value
    run.pop("id")
    with pytest.raises(ValueError):
        holiday_live.verify(pairs.stamp(run))


def test_failed_service_call_cannot_count_as_correct():
    run = load("holiday-live")
    run["rows"] = [
        {"http": 429, "ns": 123, "wait": 30},
        {"skipped": True},
        {"skipped": True},
    ]
    run.pop("id")
    assert holiday_live.verify(pairs.stamp(run)) == [
        "unavailable",
        "skipped",
        "skipped",
    ]


def test_select_only_approved_followups_and_count_once():
    first, repeat = review.targeted_runs()
    assert len(first["rows"]) == 30
    assert len(repeat["rows"]) == 24
    d = review.study_summary()
    assert d["first_correct"] == 11 and d["repeat_correct"] == 24
    assert (
        d["examples"][1]["advice"]
        and d["examples"][1]["outcome"]["grade"] == "unsupported_answer"
    )
    assert d["examples"][1]["repeat"]["grade"] == "abstained"
    assert d["analysis"]["distinct_scheduled"] == 6
    assert d["analysis"]["paired"]["sign_p"] is None
    for name in ("rank", "fixed", "feedback"):
        assert d["analysis"]["methods"][name]["calls"] == 4
        assert d["analysis"]["methods"][name]["correct"] == 11
    first["rows"].pop()
    with pytest.raises(ValueError):
        pairs.assemble(
            first["rows"], first["revision"], first["started"], pairs.TARGETED
        )


def test_targeted_priority_excludes_guard_holds_and_keeps_equal_cost():
    first = {
        k: {"status": "answered", "grade": "verified", "retrieved": []}
        for k in pairs.TARGETED.cases
    }
    for key, grade in zip(
        first,
        ("missing", "wrong_source", "unsupported_answer", "withheld"),
        strict=False,
    ):
        first[key]["grade"] = grade
        if grade == "withheld":
            first[key]["status"] = "withheld"
    plans, order = pairs.schedule(first, pairs.TARGETED)
    assert plans["feedback"] == list(first)[:3][::-1]
    assert list(first)[3] not in order
    assert {len(x) for x in plans.values()} == {3}
    assert len(order) == len(set(order))


def test_blinded_condition_packets_and_fixture_rating_mapping(tmp_path):
    report, questions = review.review_set(False, True)
    assert review.prepare(tmp_path, False, True)["questions_per_reviewer"] == 48
    assert questions[:24] == questions[24:]
    for side in "AB":
        ratings = {
            item_id(report, side, i): "no" if i in (0, 1, 26) else "yes"
            for i in range(48)
        }
        (tmp_path / side).write_text(
            json.dumps(
                {
                    "run": report["id"],
                    "reviewer": side,
                    "attested": True,
                    "ratings": ratings,
                }
            )
        )
    result = review.score(tmp_path / "A", tmp_path / "B", False, True)
    assert result["agreement"]["reviewed"] == 48
    assert result["paired_reviews"]["A"]["first"] == 22
    assert result["paired_reviews"]["B"]["repeat"] == 23
    assert result["paired_reviews"]["B"]["losses"] == ["learning-inside"]
