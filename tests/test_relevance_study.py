import json
from pathlib import Path

import pytest

from validation import relevance_study as study


def test_panels_have_distinct_topics_and_both_wordings():
    assert not set(study.PANEL) & set(study.CONFIRMATION)
    for panel in (study.PANEL, study.CONFIRMATION):
        assert len(panel) == 32
        assert sum(fact is None for fact, _, _ in panel.values()) == 8
        assert (
            len(
                {question for _, *questions in panel.values() for question in questions}
            )
            == 64
        )


@pytest.mark.parametrize(
    "fault", ["none", "quote", "unanswered", "plan", "repeated", "feedback"]
)
def test_regrade_does_not_accept_unverified_outcomes(fault):
    panel = {
        "leave": ["24 days", "First phrasing", "Second phrasing"],
        "unknown": [None, "Other", "Alternate"],
    }
    book = {"leave": "Employees receive 24 days each year."}
    report = {"panel": study.digest(panel), "handbook": study.digest(book)}
    for i, phase in enumerate(("first", "second")):
        report[phase] = {
            "leave": {
                "trace": str(2 * i) * 32,
                "status": "answered",
                "ns": 1000,
                "topic": "leave",
                "source": "leave",
                "retrieved": ["leave"],
                "guard": "allow",
                "quote": study.digest(book["leave"]),
                "range": [1, 1],
                "grade": "verified",
                "feedback": False,
            },
            "unknown": {
                "trace": str(2 * i + 1) * 32,
                "status": "no_evidence",
                "ns": 1000,
                "topic": None,
                "source": None,
                "retrieved": [],
                "guard": None,
                "quote": study.digest(None),
                "range": None,
                "grade": "abstained",
                "feedback": True,
            },
        }
    report["plans"] = study.field_study.assign(report["first"])[1]
    if fault == "none":
        results = study.summarize(report, book, panel)
        assert results["initial_correct"] == 2
        assert results["methods"]["rank"]["calls"] == 0
        assert results["paired"]["sign_p"] is None
        return
    if fault == "plan":
        report["plans"]["feedback"] = ["unknown"]
    elif fault == "quote":
        report["second"]["leave"]["quote"] = study.digest("Wrong")
    elif fault == "unanswered":
        report["second"]["unknown"]["quote"] = study.digest("Answer")
    elif fault == "repeated":
        report["second"]["unknown"]["trace"] = report["first"]["leave"]["trace"]
    else:
        report["second"]["unknown"]["feedback"] = "false"
    with pytest.raises(ValueError):
        study.summarize(report, book, panel)


def test_archived_selection_was_frozen_before_alternates():
    folder = Path(__file__).resolve().parents[1] / "docs" / "evidence-defence"
    for name in ("baseline", "repaired", "fresh", "recheck", "final"):
        report = json.loads((folder / f"relevance-{name}.json").read_text("utf8"))
        checkpoint = json.loads(
            (folder / f"relevance-{name}.first.json").read_text("utf8")
        )
        assert checkpoint == {
            k: v for k, v in report.items() if k not in ("second", "summary")
        }
        assert checkpoint["plans"] == study.field_study.assign(checkpoint["first"])[1]
        panel = study.CONFIRMATION if name in {"fresh", "recheck"} else study.PANEL
        assert checkpoint["panel"] == study.digest(panel)
