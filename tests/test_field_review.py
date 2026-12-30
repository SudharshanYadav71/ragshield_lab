import itertools
import json
import math

import pytest

from validation import field_review, study_plan, traffic_counts
from validation.handbook_review import item_id


def test_assignment_and_scoring_use_the_frozen_plans_only(tmp_path):
    result = field_review.prepare(tmp_path)
    assert result["questions_per_reviewer"] == 48
    report = field_review.review_set()
    labels = {
        i: "yes" if r["grade"] in {"verified", "abstained"} else "no"
        for i, r in enumerate(report["rows"])
    }
    check = field_review.compare(report, labels)
    assert check["totals"]["feedback_correct"] == 20
    assert check["totals"]["retrieval_correct"] == 16
    assert check["paired"] == {"discordant": 4, "sign_p": 0.125, "status": "computed"}
    orders = []
    for side in ("A", "B"):
        html = (tmp_path / f"Field-review-{side}.html").read_text("utf8")
        packet = json.loads(html.split("const packet = ", 1)[1].split(";\n", 1)[0])
        assert len({x["id"] for x in packet["items"]}) == 48
        assert all(
            set(x) == {"id", "question", "answer", "citation"} for x in packet["items"]
        )
        orders.append([x["question"] for x in packet["items"]])
        assert sorted(orders[-1]) == sorted(report["questions"])
    assert orders[0] != orders[1]

    def fixture(side, ratings):
        path = tmp_path / f"fixture-{side}.json"
        path.write_text(
            json.dumps(
                {
                    "run": report["id"],
                    "reviewer": side,
                    "attested": True,
                    "ratings": {
                        item_id(report, side, i): v for i, v in ratings.items()
                    },
                }
            )
        )
        return path

    a = fixture("A", labels)
    b = fixture("B", {**labels, 0: "yes" if labels[0] == "no" else "no"})
    assert field_review.review_status(tmp_path)["human"] == {"state": "pending"}
    (tmp_path / "Field-A-complete.json").write_bytes(a.read_bytes())
    assert field_review.review_status(tmp_path)["human"] == {"state": "one_received"}
    (tmp_path / "Field-B-complete.json").write_bytes(b.read_bytes())
    status = field_review.review_status(tmp_path)
    assert status["human"]["disputed"] == 1
    assert "question" not in json.dumps(status) and "ratings" not in json.dumps(status)
    scored = field_review.score(a, b)
    assert scored["agreement"]["agreement"] == 47 / 48
    assert len(scored["review_together"]) == 1
    assert scored["comparisons"]["A"] == check
    assert scored["comparisons"]["B"]["totals"]["feedback_extra"] == 8
    with pytest.raises(ValueError):
        field_review.score(a, a)
    with pytest.raises(ValueError):
        field_review.score(b, a)
    with pytest.raises(ValueError):
        field_review.score(a, fixture("B", {0: "yes"}))


def test_joint_budget_feasibility_matches_exhaustive_binary_outcomes():
    # All paired outcomes and starting labels for up to five topics.
    for n in range(1, 6):
        for a, b, c in itertools.product(range(n + 1), repeat=3):
            if a + b + c > n:
                continue
            f = [1] * a + [0] * b + [1] * c + [0] * (n - a - b - c)
            r = [0] * a + [1] * b + [1] * c + [0] * (n - a - b - c)
            possibilities = set()
            for start in itertools.product([0, 1], repeat=n):
                nf, nr = (
                    sum(x != y for x, y in zip(start, arm, strict=True))
                    for arm in (f, r)
                )
                possibilities.update(
                    (sum(start), u, v)
                    for u in range(nf, n + 1)
                    for v in range(nr, n + 1)
                )
            for i, u, v in itertools.product(range(n + 1), repeat=3):
                group = {
                    "feedback_only": a,
                    "retrieval_only": b,
                    "both_correct": c,
                    "both_incorrect": n - a - b - c,
                    "initial_correct": i,
                    "feedback_followups": u,
                    "retrieval_followups": v,
                }
                assert traffic_counts.feasible(group) == ((i, u, v) in possibilities)


def test_feasible_margins_can_have_infeasible_joint_outcomes():
    group = {
        "feedback_only": 1,
        "retrieval_only": 1,
        "both_correct": 0,
        "both_incorrect": 0,
        "initial_correct": 1,
        "feedback_followups": 1,
        "retrieval_followups": 1,
    }
    with pytest.raises(ValueError, match="shared initial"):
        traffic_counts.analyze({"answer": group, "decline": group})


def test_sign_test_handles_large_counts_without_pretending_zero():
    assert traffic_counts.paired_counts(0, 0)["sign_p"] is None
    assert traffic_counts.paired_counts(1_000_000, 1_000_000)["sign_p"] == 1
    assert (
        traffic_counts.paired_counts(1_000_000, 0)["status"]
        == "below floating-point range"
    )
    for k in (240, 499, 512):
        expected = 2 * sum(math.comb(1050, i) for i in range(k + 1)) / 2**1050
        assert traffic_counts.paired_counts(k, 1050 - k)["sign_p"] == pytest.approx(
            expected, rel=1e-10, abs=0
        )


def test_local_aggregate_status_never_echoes_invalid_input(tmp_path):
    group = {
        "feedback_only": 1,
        "retrieval_only": 0,
        "both_correct": 4,
        "both_incorrect": 1,
        "initial_correct": 4,
        "feedback_followups": 1,
        "retrieval_followups": 1,
    }
    file = tmp_path / "Enterprise-counts.json"
    file.write_text(json.dumps({"answer": group, "decline": group}))
    result = field_review.review_status(tmp_path)
    assert result["enterprise"]["counts"]["totals"]["total"] == 12
    assert result["enterprise"]["counts"]["paired"]["sign_p"] == 0.5
    file.write_text('{"answer": "private"}')
    (tmp_path / "Field-B-complete.json").write_text('{"notes":"private"}')
    result = field_review.review_status(tmp_path)
    assert result == {k: {"state": "invalid"} for k in ("human", "enterprise")}


def test_design_power_and_overlap_bounds():
    assert study_plan.cutoff(4) == -1
    assert study_plan.cutoff(6) == 0
    assert study_plan.design(36, 8, 6, 1, 1)["probability_of_rejection"] == 0
    assert study_plan.design(36, 8, 5, 1, 1)["probability_of_rejection"] == 1
    assert study_plan.design(36, 8, 5, 0.5, 1)["probability_of_rejection"] == 1 / 64
    assert study_plan.design(36, 8, 5, 1, 0.5)["probability_of_rejection"] == 1 / 32
    for n in range(1, 80):
        assert study_plan.conditional_power(n, 0.5) <= 0.05
    with pytest.raises(ValueError):
        study_plan.design(10, 8, 2, 0.5, 0.7)
    with pytest.raises(ValueError):
        study_plan.design(10, 5, 2, math.nan, 0.7)
