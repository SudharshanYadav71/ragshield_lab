import subprocess

import pytest

from validation import ecc_verify as check


def test_wording_pairs_keep_answer_and_feedback_errors_separate():
    panel = {"leave": ["24 days"], "unlisted": [None], "travel": ["two weeks"]}
    first = {
        "leave": {"grade": "verified", "feedback": False},
        "unlisted": {"grade": "abstained", "feedback": True},
        "travel": {"grade": "verified", "feedback": False},
    }
    second = {
        "leave": {"grade": "verified", "feedback": True},
        "unlisted": {"grade": "abstained", "feedback": False},
        "travel": {"grade": "wrong_fact", "feedback": False},
    }
    score = check.score_pairs({"first": first, "second": second}, panel)
    assert (score.total, score.either, score.both, score.joint) == (3, 3, 2, 0)
    assert (score.missed, score.extra) == (1, 1)
    assert not score.passed


def test_two_bad_replies_are_not_a_recovery():
    bad = {"unknown": {"grade": "unsupported_answer", "feedback": True}}
    score = check.score_pairs({"first": bad, "second": bad}, {"unknown": [None]})
    assert score.either == score.both == score.joint == 0
    assert not score.passed


def test_correct_abstention_needs_both_review_events():
    row = {"gap": {"grade": "abstained", "feedback": True}}
    assert check.score_pairs({"first": row, "second": row}, {"gap": [None]}).passed
    assert not check.score_pairs({"first": {}, "second": {}}, {}).passed


@pytest.mark.parametrize("total,passed", [(0, 0), (4, 3)])
def test_skipped_or_empty_suite_is_not_a_pass(total, passed):
    with pytest.raises(ValueError):
        check.require_all(total, passed)


def test_failed_command_exits_without_saving_output_or_credentials(
    monkeypatch, tmp_path
):
    monkeypatch.setenv("OPENROUTER_API_KEY", "synthetic")
    monkeypatch.setenv("RAGSHIELD_DB", "existing")

    def fail(args, **kwargs):
        env = kwargs["env"]
        assert "OPENROUTER_API_KEY" not in env
        assert "RAGSHIELD_DB" not in env
        raise subprocess.CalledProcessError(3, args, output="private test detail")

    monkeypatch.setattr(subprocess, "run", fail)
    monkeypatch.setattr(check, "REPORT", tmp_path / "result.md")
    assert check.main(["--code-only"]) == 1
    text = check.REPORT.read_text("utf8")
    assert "FAIL" in text and "private test detail" not in text
    assert "OPENROUTER_API_KEY" not in text


@pytest.fixture
def local_checks(monkeypatch, tmp_path):
    monkeypatch.setattr(check, "REPORT", tmp_path / "result.md")
    monkeypatch.setattr(check, "lint", lambda: "OK")
    monkeypatch.setattr(check, "backend", lambda tmp: "OK")
    monkeypatch.setattr(check, "dashboard", lambda tmp: "OK")
    return check.REPORT


def test_missing_handbook_must_not_pass_as_verified(local_checks, tmp_path):
    assert check.main(["--northstar", str(tmp_path)]) == 1
    assert "FAIL **Northstar archive**" in local_checks.read_text("utf8")
    assert check.main(["--code-only"]) == 0
    assert "NOT RUN **Northstar archive**" in local_checks.read_text("utf8")


def test_interrupted_check_cannot_leave_previous_pass(local_checks, monkeypatch):
    def cancel():
        raise KeyboardInterrupt

    local_checks.write_text("PASS", encoding="utf8")
    monkeypatch.setattr(check, "lint", cancel)
    with pytest.raises(KeyboardInterrupt):
        check.main([])
    assert "INCOMPLETE" in local_checks.read_text("utf8")
