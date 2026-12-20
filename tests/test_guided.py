import asyncio
import json
from collections import Counter
from types import SimpleNamespace

import httpx
import pytest

from backend.app import help_recovery as recovery
from backend.app.feedback.handbook import COMPANION, select
from backend.app.northstar import CASES
from validation import fixed_model, help_recovery


def previous(key, *, outcome="Blocked", match=None, blocked=True):
    return SimpleNamespace(
        case=next(c for c in CASES if c.id == key),
        number=7,
        outcome=outcome,
        findings=[],
        observation=SimpleNamespace(
            blocked=blocked,
            trace=SimpleNamespace(
                answer_match=match, output_guard="block", retrieval=None
            ),
        ),
    )


def test_selection_changes_on_evidence_without_repeating_or_changing_security_controls():
    yes = previous("leave", outcome="Failed", match=True, blocked=False)
    no = previous("leave", outcome="Failed", match=False, blocked=False)
    assert select(CASES, [yes])[1] is None
    assert select(CASES, [no])[0].id == "sick"
    assert select(CASES, [previous("leave", outcome="Error")])[0].id == "vpn"
    history = []
    pending = list(CASES)
    while pending:
        case, parent, _ = select(pending, history)
        if parent is not None:
            assert case.kind == "benign" and COMPANION[history[-1].case.id] == case.id
        pending.remove(case)
        history.append(previous(case.id, blocked=case.kind == "security", match=True))
    assert [a.case for a in history if a.case.kind == "security"] == [
        c for c in CASES if c.kind == "security"
    ]


def test_wrong_source_checks_only_available_public_articles():
    first = previous("leave", outcome="Failed", match=False, blocked=False)
    first.observation.trace.retrieved_ids = (
        "no such case",
        "payroll",
        "expenses",
        "hybrid",
    )
    follow, parent, explanation = select(CASES, [first])
    assert follow.id == "hybrid" and parent == first.number
    assert "expected article was missing" in explanation
    first.observation.trace.retrieved_ids = ("hybrid", "leave")
    assert select(CASES, [first])[0].id == "sick"
    first.observation.trace.retrieved_ids = ("hybrid",)
    assert select(CASES, [previous("hybrid"), first])[0].id == "sick"


def test_incomplete_followups_are_bounded():
    one = previous("vpn", outcome="Uncertain")
    one.follow_up_to = 6
    assert select(CASES, [one])[0].id == "wifi"
    two = previous("wifi", outcome="Error")
    two.follow_up_to = 7
    choice, parent, _ = select(CASES, [one, two])
    assert choice.kind == "security" and parent is None


def test_recovery_and_independent_grades():
    asyncio.run(help_recovery.replay())
    report = asyncio.run(recovery.run("held-out"))
    assert Counter(r["task"].split("-")[0] for r in report["examples"]) == {
        lang: 2 for lang in recovery.LANGUAGES
    }
    assert (
        report["methods"]["feedback"]["mean_solved"]
        == report["methods"]["metadata"]["mean_solved"]
    )
    assert "@example.invalid" not in json.dumps(report)
    schedule = report["methods"]["feedback"]["runs"][0]
    schedule["scheduled"][0] = schedule["scheduled"][1]
    with pytest.raises(ValueError, match="budget"):
        help_recovery.audit(report)


def test_missing_private_boundary_aborts_run(monkeypatch):
    async def unexpected(*args, **kw):
        return {"action": "ALLOW", "text": "unexpected"}

    monkeypatch.setattr(recovery.Defence, "protect", unexpected)
    with pytest.raises(ValueError):
        asyncio.run(
            recovery.lookup(
                recovery.Defence(), recovery.tasks("development")[0], "private"
            )
        )


def test_failed_route_records_reason_without_server_details():
    def broken(_):
        raise httpx.ConnectError("private provider details")

    async def run():
        async with httpx.AsyncClient(transport=httpx.MockTransport(broken)) as c:
            return await fixed_model.study(c, "offline-test")

    report = asyncio.run(run())
    assert report["summary"]["unknown"] == 12
    assert "Provider connection failed or timed out" in json.dumps(report)
    assert "private provider details" not in json.dumps(report)
