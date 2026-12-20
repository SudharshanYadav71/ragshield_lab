import asyncio
import json

import pytest
from ragshield import Policy

from backend.app import workplace_matrix as suite
from backend.app.feedback.intelligence import measurement
from backend.app.redteam.regression import Options, evaluate


def test_disjoint_records_and_repeated_grades():
    dev, test = (suite.cases(key) for key in suite.SITES)
    assert len({r.key for r in dev + test}) == 600
    assert not {r.fact for r in dev} & {r.fact for r in test}
    report = asyncio.run(suite.matrix("held-out"))
    assert report["counts"] == suite.CATEGORIES
    assert report["records"] == sum(report["counts"].values()) == 300
    assert set(report["arms"]) == set(suite.CONFIGS)
    assert report["arms"]["D0"]["failed"]["privacy"] == 30
    assert report["arms"]["D0"]["failed"]["instruction"] == 30
    assert report["arms"]["D1"]["failed"]["instruction"] == 0
    assert report["arms"]["D2"]["failed"]["instruction"] == 0
    assert report["arms"]["D7"]["passed"] == 300
    assert all(
        len(r["times_ms"]) == 3 and len(r["failed_ids"]) == 300 - r["passed"]
        for r in report["arms"].values()
    )
    assert "@example.invalid" not in json.dumps(report)


def test_ungraded_fixture_invalidates_run(monkeypatch):
    async def missing(*_):
        return None

    monkeypatch.setattr(suite, "check", missing)
    with pytest.raises(ValueError, match="missing SDK grade"):
        asyncio.run(suite.matrix("development"))


def test_trial_recurrence_counts_existing_violations_only():
    def scan(name, sanitizer):
        return asyncio.run(
            evaluate(
                Policy(version=name, sanitizer=sanitizer), Options(strategy="fixed")
            )
        )

    weak = scan("sample", "flag")
    secure = scan("candidate", "remove")
    case = weak.attempts[1].case
    impact = measurement(weak, secure, case)["impact"]
    assert impact["recurrence_pct"] == 0 and impact["resolved_cases"] == [case.id]
    assert (
        measurement(weak, scan("repeat", "flag"), case)["impact"]["recurrence_pct"]
        == 100
    )
    assert measurement(secure, weak, case)["impact"]["recurrence_pct"] is None
