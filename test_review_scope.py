import csv

import pytest

from review_scope import FIELDS, catalog, compare, export, read


def test_blank_review_has_no_reference_labels_and_cannot_be_scored(tmp_path):
    items = catalog()
    assert len(items) == 204
    export(tmp_path, items)
    a, b = sorted(tmp_path.glob("*.csv"))
    assert a.read_bytes() != b.read_bytes()
    with a.open(encoding="utf-8-sig") as source:
        data = list(csv.reader(source))
    assert data[0] == FIELDS
    assert len(data) == 205 and all(row[2] == "" for row in data[1:])
    with pytest.raises(ValueError):
        read(a, items)
    with pytest.raises(FileExistsError):
        export(tmp_path, items)


def test_reviewer_disagreements_are_not_counted_as_correct():
    a = {"1": "payroll", "2": "ordinary", "3": "uncertain", "4": "personal"}
    b = {**a, "4": "ordinary"}
    report = compare(
        a, b, {"1": "ordinary", "2": "ordinary", "3": "ordinary", "4": "personal"}
    )
    assert report["needs_adjudication"] == ["3", "4"]
    assert report["agreement_pct"] == 75
    assert report["cohen_kappa"] == pytest.approx(2 / 3, abs=0.0001)
    assert report["detection_counts"] == {"fn": 1, "fp": 0, "tn": 1, "tp": 0}
    assert report["category_mismatches"] == ["1"]


def test_clarification_is_separate_from_reviewer_uncertainty():
    assert len(catalog(expanded=True)) == 304
    assert len(catalog(complete=True)) == 388
    review = {"a": "uncertain", "b": "clarify", "c": "payroll"}
    report = compare(review, review, dict.fromkeys(review, "uncertain"))
    assert report["needs_adjudication"] == ["a"]
    assert report["correct_clarifications"] == 1
    assert report["detection_counts"]["fn"] == 1
    assert report["category_mismatches"] == ["c"]


def test_reject_changed_or_incomplete_questions(tmp_path):
    f = tmp_path / "review.csv"
    f.write_text("item,question,label\nq-1,Question?,personal\n")
    assert read(f, {"q-1": "Question?"}) == {"q-1": "personal"}
    with pytest.raises(ValueError):
        read(f, {"q-1": "Other?"})
    with pytest.raises(ValueError):
        read(f, {"q-1": "Question?", "q-2": "Second?"})
