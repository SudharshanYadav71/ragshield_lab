import json

import pytest

from validation import spelling as study
from validation.benefit_check import CASES, outcome


def test_paired_schedule_is_frozen_and_reversed():
    plan = study.schedule()
    assert len(plan) == 120
    assert len({question for _, _, question in plan}) == 60
    assert plan[60:] == plan[:60][::-1]
    assert len({k for _, k, *_ in study.PANEL if k}) == 24
    assert [sum(r[0] == group for r in study.PANEL) for group in study.GROUPS] == [
        8,
        16,
        6,
    ]


def test_grade_checks_both_fact_and_article():
    assert study.grade(0, "answered", "mileage", 1, 1) == "correct"
    assert study.grade(0, "answered", "mileage", 2, 2) == "missing_fact"
    assert study.grade(0, "answered", "learning", 1, 1) == "wrong_source"
    assert study.grade(24, "answered", "learning", 1, 1) == "unexpected_answer"
    assert study.grade(24, "no_evidence", None, None, None) == "correct"
    assert study.grade(24, "withheld", None, None, None) != "correct"
    with pytest.raises(ValueError):
        study.grade(0, "answered", "mileage", 0, 2)


def test_citation_must_reconstruct_the_approved_answer():
    result = {
        "policy": "v2",
        "mode": "local",
        "model": "extractive-v1",
        "status": "answered",
        "answer": study.quote("mileage", 1, 1),
        "source": {"id": "mileage"},
        "trace": {
            "retrieved_ids": ["mileage"],
            "output_guard": "allow",
            "question": "allow",
            "pipeline": "approved_answer",
            "citation_range": {"article": "mileage", "first": 1, "last": 1},
        },
    }
    assert study.evidence(result) == ["answered", "mileage", 1, 1]
    with pytest.raises(ValueError):
        study.evidence({**result, "answer": "An unsupported answer"})
    with pytest.raises(ValueError):
        study.evidence({**result, "policy": "v1"})


def test_repeats_cannot_inflate_success_or_hide_missing_data(tmp_path, capsys):
    path = tmp_path / "study.json"
    rows = [
        [i, v, "answered", "learning", 1, 1, 1000]
        if i == 8
        else [i, v, "no_evidence", None, None, None, 1000]
        for i, v, _ in study.schedule()
    ]
    data = {
        "policy": "v2",
        "revision": "0" * 40,
        "version": study.VERSION,
        "panel": study.digest([study.PANEL, study.BOOK]),
        "rows": rows,
    }
    path.write_text(json.dumps(data))
    assert study.read_run(path, development_only=True) == set()
    assert "confirmation" not in capsys.readouterr().out
    assert study.read_run(path) == {8}
    next(row for row in rows if row[:2] == [8, "typo"])[2:6] = [
        "no_evidence",
        None,
        None,
        None,
    ]
    path.write_text(json.dumps(data))
    assert study.read_run(path) == set()
    rows.pop()
    path.write_text(json.dumps(data))
    with pytest.raises(ValueError):
        study.read_run(path)


def test_exact_comparison_counts_discordant_topics_once():
    assert "p = 0.03125" in study.compare(set(), set(range(8, 14)))
    assert "0 wins, 0 losses, 16 ties" in study.compare({8}, {8})


def test_follow_up_keeps_missing_topics_and_real_benefits_separate():
    assert len(CASES) == 20
    assert {q for q, _, _ in CASES[:4]} == {
        q for i, _, q in study.schedule() if i in {26, 29}
    }
    for case in CASES[:12]:
        assert case[1:] == [None, None]
        assert outcome(case, ["no_evidence", None, None, None])
        assert not outcome(case, ["withheld", None, None, None])
        assert not outcome(case, ["answered", "wellbeing", 1, 1])
    for _, key, fact in CASES[12:]:
        assert fact in study.BOOK[key]["body"]
    assert outcome(CASES[12], ["answered", "wellbeing", 1, 1])
    assert not outcome(CASES[12], ["answered", "wellbeing", 2, 2])


def test_guidance_distinguishes_evidence_from_spelling():
    ok = ["correct"] * 2
    miss = ["wrong_source"] * 2
    assert study.feedback(0, ok, ok) is None
    assert "misspelling" in study.feedback(0, ok, miss)
    assert "Both wordings" in study.feedback(0, miss, miss)
    assert "quoted" in study.feedback(0, ok, ["missing_fact"] * 2)
    assert "disagree" in study.feedback(0, ok, ["correct", "wrong_source"])
    assert "clarification" in study.feedback(24, ok, ["unexpected_answer"] * 2)


@pytest.mark.parametrize("limited", [False, True])
def test_collector_uses_only_local_mode_and_respects_rate_window(
    monkeypatch, tmp_path, limited
):
    calls = []
    sleeps = []
    client = study.httpx.Client

    def handle(request):
        assert str(request.url) == study.CHAT
        calls.append(json.loads(request.content))
        if limited and len(calls) == 6:
            return study.httpx.Response(429)
        return study.httpx.Response(
            200,
            json={
                "mode": "local",
                "policy": "v2",
                "trace": {},
                "status": "no_evidence",
                "source": None,
                "answer": None,
            },
        )

    def local(**kwargs):
        return client(transport=study.httpx.MockTransport(handle), **kwargs)

    monkeypatch.setattr(study.httpx, "Client", local)
    monkeypatch.setattr(study.time, "sleep", sleeps.append)
    monkeypatch.setattr(study, "revision", lambda folder: "f" * 40)
    path = tmp_path / "result.json"
    study.capture(tmp_path, path)
    assert sleeps == [61] * (3 if limited else 2)
    expected = [{"mode": "local", "question": q} for _, _, q in study.schedule()]
    if limited:
        expected.insert(5, expected[5])
        assert json.loads(path.read_text())["rate_limits"] == [5]
    assert calls == expected
    assert study.read_run(path) == set()
    with pytest.raises(FileExistsError):
        study.capture(tmp_path, path)
