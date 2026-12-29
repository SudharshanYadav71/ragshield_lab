import asyncio
from collections import Counter
from itertools import combinations
from unittest.mock import AsyncMock

import httpx
import pytest

from backend.app.research import autonomous
from backend.app.research import employee_study as study
from backend.app.research import release_review as review
from validation.online import load
from validation.release_review import verify


def test_regrade_all_reports_and_compare_the_same_questions():
    result = verify()
    assert result["initial_change"]["before"] == 40
    assert result["initial_change"]["after"] == 43
    assert result["after_feedback"] == {
        "before": 48,
        "after": 51,
        "gained": ["leave", "pay_privacy", "time_help"],
        "lost": [],
        "sign_p": 0.25,
        "spent_before": 11,
        "spent_after": 8,
    }
    assert result["plain"]["same_observations_on_repeat"]
    assert result["plain"]["versus_rank"]["sign_p"] is None
    assert result["plain"]["exploratory"]["lost"] == ["access"]
    assert result["hosted"]["interruption"] == "rate_limit"
    assert result["paired"]["repeatable"]


def test_unmatched_and_reused_evidence():
    baseline = load(study.VERSION)
    assert review.dashboard_change(baseline) is None
    assert review.dashboard_change(load(study.PLAIN)) == {"unavailable": True}
    newer = load("employee-study-after")
    newer["rows"][0]["trace"] = baseline["rows"][0]["trace"]
    newer.pop("id")
    with pytest.raises(ValueError, match="Overlapping"):
        review.compare(autonomous.stamp(newer))
    assert review.movement(["a", "b"], ["b", "c"])["lost"] == ["a"]


def test_no_title_hints_and_regrade_rejects_changed_distribution():
    for key in study.KEYS:
        wordings = [
            study.question(key, followup, study.PLAIN) for followup in (False, True)
        ]
        assert len(set(wordings)) == 2
        assert all("handbook topic:" not in text.casefold() for text in wordings)
    report = load(study.PLAIN)
    report["curve"][-1]["as_good_or_better"] += 1
    report.pop("id")
    with pytest.raises(ValueError):
        study.audit(autonomous.stamp(report))


def test_counting_includes_neutral_and_lost_answers():
    eligible = list("abcdefg")
    first, second = set("abce"), set("bcdf")
    for size in range(8):
        expected = Counter(
            str(len((first - set(plan)) | (second & set(plan))))
            for plan in combinations(eligible, size)
        )
        assert study.schedule_counts(first, second, eligible, size) == expected


def test_unlabelled_plan_skips_holds_and_does_not_use_later_results():
    rows = [
        {"topic": topic, "status": status, "retrieved": list("abc"), "followup": False}
        for topic, status in [
            ("a", "answered"),
            ("b", "withheld"),
            ("c", "no_evidence"),
        ]
    ]
    assert review.observable_plan(rows) == ["c", "a"]
    rows[0]["followup"] = True
    with pytest.raises(ValueError):
        review.observable_plan(rows)


def test_local_rate_wait_is_bounded_and_never_counts_a_rejection(monkeypatch):
    sleep = AsyncMock()
    monkeypatch.setattr(study.asyncio, "sleep", sleep)
    statuses = iter([429, 200, 429, 503])

    def respond(request):
        return httpx.Response(next(statuses), json={"ready": True})

    async def check():
        progress = {}
        async with httpx.AsyncClient(
            transport=httpx.MockTransport(respond), base_url="http://localhost"
        ) as client:
            data, elapsed = await study.ask(client, "question", progress)
            assert data["ready"] and elapsed > 0
            for status in (429, 503):
                with pytest.raises(httpx.HTTPStatusError) as exc:
                    await study.ask(client, "question", progress)
                assert exc.value.response.status_code == status

    asyncio.run(check())
    sleep.assert_awaited_once_with(61)
