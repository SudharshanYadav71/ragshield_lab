import json

import pytest

from validation import pairs_review as review
from validation import workplace_pairs as pairs
from validation.handbook_review import item_id
from validation.online import load


def test_first_attempts_and_repeated_questions_counted_separately():
    result = review.published()
    assert (result["first_correct"], result["repeat_correct"]) == (18, 24)
    assert len(result["examples"]) == 24
    assert result["holdout"]["first_correct"] == 13
    assert (
        result["holdout"]["repeat_correct"] == len(result["holdout"]["examples"]) == 20
    )
    travel = result["examples"][5]
    assert travel["original"]["grade"] == "wrong_source"
    assert "$90" in travel["repeat"]["excerpt"]
    for phase, initial, score, k in (("initial", 13, 15, 8), ("repeat", 35, 36, 1)):
        methods = result[phase]
        assert methods["initial"]["correct"] == initial
        for name in ("rank", "feedback", "fixed"):
            assert methods[name]["calls"] == k
        assert methods["rank"]["correct"] == methods["feedback"]["correct"] == score
        assert methods["fixed"]["correct"] == score - 1


@pytest.mark.parametrize("change", ["grade", "trace", "order", "extra"])
def test_corrupt_workplace_archive(change):
    run = load("workplace-pairs-initial")
    rows = run["rows"]
    if change == "grade":
        rows[0]["grade"] = "wrong_source"
    elif change == "trace":
        rows[-1]["trace"] = rows[0]["trace"]
    elif change == "order":
        rows[-2], rows[-1] = rows[-1], rows[-2]
    else:
        rows[0]["extra"] = True
    with pytest.raises(ValueError):
        pairs.assemble(rows, run["revision"], run["started"])


@pytest.mark.parametrize("fresh,count", [(True, 24), (False, 72)])
def test_blind_forms_and_scoring_on_test_fixtures(tmp_path, fresh, count):
    run, questions = review.review_set(fresh)
    assert review.prepare(tmp_path, fresh)["questions_per_reviewer"] == count
    packets = [review.transfer_review.packet(run, side, questions) for side in "AB"]
    assert {i["question"] for i in packets[0]["items"]} == set(questions)
    assert {i["id"] for i in packets[0]["items"]}.isdisjoint(
        i["id"] for i in packets[1]["items"]
    )
    assert all(
        set(item) == {"question", "answer", "citation", "id"}
        for item in packets[0]["items"]
    )
    a, b = tmp_path / "A.json", tmp_path / "B.json"
    for path, side in ((a, "A"), (b, "B")):
        path.write_text(
            json.dumps(
                {
                    "run": run["id"],
                    "attested": True,
                    "reviewer": side,
                    "ratings": {
                        item_id(run, side, i): "no" if i == 0 and side == "A" else "yes"
                        for i in range(count)
                    },
                }
            )
        )
    result = review.score(a, b, fresh)
    assert result["agreement"]["reviewed"] == count
    assert result["agreement"]["agreement"] == pytest.approx((count - 1) / count)
    if not fresh:
        assert result["primary_A_selects_B_scores"]["methods"]["feedback"]["calls"] == 1
        assert (
            result["sensitivity_B_selects_A_scores"]["methods"]["feedback"]["calls"]
            == 0
        )
    with pytest.raises(ValueError):
        review.score(b, a, fresh)
    with pytest.raises(ValueError):
        review.score(a, a, fresh)
