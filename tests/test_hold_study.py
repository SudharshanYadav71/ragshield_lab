import json

import pytest
from ragshield import Defence

from backend.app.feedback import public_checks
from backend.app.feedback.hold_ranking import order
from validation import hold_protocol, hold_study, hold_transfer


def test_publication_replays_all_decisions_and_the_displayed_scores():
    report = json.loads(hold_study.ARCHIVE.read_text("utf8"))
    assert hold_transfer.dashboard(report) == json.loads(
        hold_transfer.SUMMARY.read_text("utf8")
    )
    for rows in report["rows"].values():
        for row in rows:
            for path in row["paths"].values():
                assert len(path) == len({k for k, _ in path}) == hold_protocol.BUDGET
                assert all(k != row["incident"] for k, _ in path)
            assert row["paths"]["feedback"][0] == row["paths"]["static"][0]
    # Literal policy also holds "directory" when "director" is configured.
    # Preserve these cases, even though they are harder for a whole-word ranker.
    assert len(report["rows"]["single"][57]["held"]) == 7


def test_replay_refuses_modified_selection_and_duplicates():
    report = json.loads(hold_study.ARCHIVE.read_text("utf8"))
    report["rows"]["single"][-1]["paths"]["feedback"][0][1] = "false"
    with pytest.raises(ValueError, match="Different results"):
        hold_study.verify(report)
    report["rows"]["single"][-1] = report["rows"]["single"][0]
    with pytest.raises(ValueError, match="Missing, duplicated"):
        hold_study.summarize(report["rows"])


def test_paired_sign_test_uses_handbooks_and_keeps_ties():
    assert hold_study.contrast([0, 0])["p"] == 1
    test = hold_study.contrast([1, 3, 1, 1, 0, 0])
    assert test["p"] == 0.125 and test["ties"] == 2 and not test["positive"]
    assert not hold_study.contrast([-1] * 15)["positive"]


def test_ranking_uses_only_visible_evidence_and_discards_words_from_passes():
    catalog = {
        "start": {"alpha", "beta"},
        "check": {"alpha", "beta"},
        "other": {"beta"},
        "next": {"alpha"},
    }
    assert order(catalog, {"start": True})[0] == "check"
    assert order(catalog, {"start": True, "other": False}) == ["check", "next"]
    with pytest.raises(ValueError):
        order(catalog, {"start": False})


def test_adaptive_diagnostic_uses_only_filter_evidence(monkeypatch):
    called = []

    def next_choice(catalog, history):
        called.append(dict(history))
        return order(catalog, history)

    monkeypatch.setattr(public_checks.hold_ranking, "order", next_choice)
    sdk = Defence(hold_study.BASE.model_copy(update={"sensitive_terms": ("payslip",)}))
    detail = public_checks.related_check(sdk, "payroll")
    assert [len(h) for h in called] == [1, 2, 3]
    assert len(detail["checks"]) == 4 and "payslip" not in json.dumps(detail).lower()
    called.clear()
    monkeypatch.setattr(public_checks, "check", lambda *_: "context_held")
    assert "general" in public_checks.related_check(sdk, "payroll")["note"]
    assert not called
