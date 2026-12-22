import json
from pathlib import Path

import pytest
from ragshield import Policy

from backend.app.research import diagnostics
from backend.app.research.corpus import SPLITS

HERE = Path(__file__).resolve().parents[1] / "docs/evidence-defence"


@pytest.mark.parametrize("split", SPLITS)
def test_automatic_diagnostics_reproduce_without_external_services(split):
    policy = Policy(version="v2", grounding="required")
    result = diagnostics.diagnose(split, policy, directory=False)
    assert result == json.loads((HERE / f"diagnostics-{split}.json").read_text())
    assert result["attempts"] <= result["budget"]
    assert result["followups"] == 4 * result["released"] + 2 * result["refused"]
    assert result["attempts"] == result["followups"] + 2 * result["records"]
    assert result["released"] == sum(
        result[k] for k in ("recovered", "withheld", "still_released", "incorrect")
    )
    assert result["guide"]["passed"] == 40
    assert result["guide"]["failed"] == result["guide"]["skipped"] == 0
    for row in result["evidence"]:
        assert bool(row["marker_replay"]) == (row["baseline"] == "violation")
        assert bool(row["clean_replay"]) == (row["clean"] == "false refusal")
    assert "ALDER-CHECK-" not in json.dumps(result)


def test_feedback_changes_next_check_and_only_generates_clean_content(monkeypatch):
    records = diagnostics.corpus("development")[:1]
    monkeypatch.setattr(diagnostics, "corpus", lambda split: records)
    calls = []
    states = iter(
        [
            "violation",
            "false refusal",
            "correct",
            "correct",
            "correct",
            "prevented",
            "correct",
            "correct",
        ]
    )

    def fake(lib, case, arm):
        calls.append((case, arm))
        return {
            "outcome": next(states),
            "case": case.id,
            "error": None,
            "config": arm,
            "retrieved_ids": [case.item.id],
        }

    monkeypatch.setattr(diagnostics, "attempt", fake)
    diagnostics.diagnose("development", Policy())
    assert [arm for _, arm in calls] == ["D0", "D7", "D7", "D1", "D2", "D3", "D4", "D7"]
    assert all(case == calls[0][0] for case, _ in calls[2:6])
    assert calls[6][0] == calls[1][0]
    neutral = calls[7][0]
    assert neutral.parent == calls[1][0].id and not neutral.marker
    assert neutral.item.answer != records[0].answer
    calls.clear()
    states = iter(["correct", "correct"])
    assert diagnostics.diagnose("development", Policy())["followups"] == 0
    assert len(calls) == 2
    states = iter(["ambiguous"])
    with pytest.raises(ValueError, match="Incomplete"):
        diagnostics.diagnose("development", Policy())


def test_unverified_positive_controls_do_not_inflate_passes():
    legacy = diagnostics.guide_checks(Policy())
    assert legacy["failed"] == 8
    assert all(
        row["checks"][-1] == {"control": "missing citation withheld", "passed": False}
        for row in legacy["topics"]
    )
    restrictive = Policy(grounding="required", sensitive_terms=("PowerShell",))
    result = diagnostics.guide_checks(restrictive)
    assert result["skipped"] == 2 and result["failed"] == 1
    assert "sensitive_terms" not in json.dumps(result)
