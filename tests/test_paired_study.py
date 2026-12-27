import asyncio
import secrets
from collections import Counter
from itertools import combinations

import pytest

from backend.app.research import autonomous, paired
from validation.online import load
from validation.paired import verify


def test_repeatability_and_application_evidence():
    summary = verify()
    assert summary["primary"] == 8
    assert summary["live"][0]["unattempted"] == 2
    assert summary["live"][1]["verified"] == 4
    assert summary["paired"]["fixed"] == {
        "guided_only": ["equipment", "expenses", "software"],
        "other_only": ["visitors"],
        "sign_p": 0.625,
        "holm_p": 1,
    }
    assert paired.paired_test({"a"}, {"a"})["sign_p"] is None


def test_uniform_exactly_matches_enumeration_including_regressions():
    report = load(paired.VERSION)
    cells = {
        (row["topic"], row["step"]): int(row["grade"] == "verified")
        for row in report["rows"]
    }
    initial = report["summary"]["initial"]
    delta = [cells[key, 1] - cells[key, 0] for key in paired.KEYS]
    assert min(delta) < 0
    for row in report["summary"]["budgets"]:
        counts = Counter(
            str(initial + sum(x)) for x in combinations(delta, row["budget"])
        )
        assert counts == row["uniform"]["distribution"]
        assert sum(counts.values()) == row["uniform"]["schedules"]


@pytest.mark.parametrize(
    "edit", ["duplicate", "later", "order", "reason", "grade", "time", "summary"]
)
def test_replay_detects_inconsistent_records_even_with_new_hash(edit):
    r = load(paired.VERSION)
    rows = r["rows"]
    if edit == "duplicate":
        rows[2]["trace"] = rows[0]["trace"]
    elif edit == "later":
        rows[21], rows[-1] = rows[-1], rows[21]
    elif edit == "order":
        rows[20], rows[21] = rows[21], rows[20]
    elif edit == "reason":
        rows[20]["reason"] = "reference"
    elif edit == "grade":
        rows[-1]["grade"] = "unknown"
    elif edit == "time":
        rows[-1]["elapsed_ms"] = -1
    else:
        r["summary"]["initial"] += 1
    r.pop("id")
    with pytest.raises(ValueError):
        paired.audit(autonomous.stamp(r))


@pytest.mark.parametrize("edit", ["wrong_topic", "continued", "trace", "missing"])
def test_live_replay_checks_stop_rule_and_identity(edit):
    good = load(paired.LIVE + "-repeat")
    reports = good["reports"]
    if edit == "wrong_topic":
        reports[0]["topic"] = "other"
    elif edit == "continued":
        reports[1] = load(paired.LIVE)["reports"][1]
    elif edit == "trace":
        reports[0]["rows"][1]["trace"] = reports[2]["rows"][1]["trace"]
    else:
        reports.pop()
    reports[0].pop("id")
    reports[0] = autonomous.stamp(reports[0])
    with pytest.raises(ValueError):
        paired.summarize_live(reports, good["revision"], good["policy"])


def test_scheduler_never_observes_unused_wordings_before_choices(monkeypatch):
    import httpx
    from ragshield import Policy

    from backend.app.northstar import Northstar

    link = Northstar(
        secrets.token_urlsafe(), httpx.MockTransport(lambda req: httpx.Response(503))
    )
    record = load(paired.VERSION)
    expected = iter(record["rows"])

    async def describe():
        return {"revision": record["revision"], "engine": "MiniLM"}

    async def observe(adapter, client, policy, split, revision, k, step):
        row = next(expected)
        assert split == "fresh" and (k, step) == (row["topic"], row["step"])
        return row["grade"], row["top_hit"], row["trace"]

    monkeypatch.setattr(link, "describe", describe)
    monkeypatch.setattr(paired, "observe_public", observe)
    report = asyncio.run(paired.study(link, Policy(version="v2"), {}))
    paired.audit(report)
    assert next(expected, None) is None
    assert report["summary"]["budgets"] == record["summary"]["budgets"]
