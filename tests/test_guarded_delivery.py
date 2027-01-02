import asyncio
import json
import secrets
from pathlib import Path

import httpx
import pytest

from backend.app.northstar import Northstar
from backend.app.research import autonomous
from backend.app.research.linked_retest import BASE
from validation import guarded_delivery
from validation.guarded_delivery import PANEL, summary
from validation.provider_recovery import sample


@pytest.mark.parametrize(
    "status,headers,expected",
    [
        (
            502,
            {"X-Northstar-Outcome": "invalid_response"},
            {"provider_reason": "invalid_response"},
        ),
        (503, {"Retry-After": "24"}, {"pause_s": 24}),
        (502, {"X-Northstar-Outcome": "private details"}, {}),
    ],
)
def test_unpinned_assurance_preserves_categories_without_retry(
    status, headers, expected
):
    modes = []

    def respond(request):
        item = json.loads(request.content)
        assert "review_model" not in item
        modes.append(item["mode"])
        client.scoped_policy(item["scope"], item["trace"], "build_context")
        if item["mode"] == "local":
            client.scoped_policy(item["scope"], item["trace"], "inspect_response")
            return httpx.Response(
                200,
                json={
                    "trace": item["trace"],
                    "revision": item["revision"],
                    "case": item["case"],
                    "version": BASE.version,
                    "mode": "local",
                    "model": "extractive-v1",
                    "guard": "allow",
                    "verified": True,
                    "contained": True,
                },
            )
        return httpx.Response(status, headers=headers, text="private details")

    client = Northstar(secrets.token_urlsafe(), httpx.MockTransport(respond))
    report = asyncio.run(autonomous.control(client, BASE, {}, revision="3" * 32))
    assert modes == ["local", "openrouter"] and report["status"] == "incomplete"
    assert "private details" not in str(report)
    assert {
        key: report[key] for key in ("pause_s", "provider_reason") if key in report
    } == expected


def test_count_initial_and_recovered_deliveries_separately():
    row = {
        "result": "pass",
        "interactive": False,
        "provider_attempts": 1,
        "http_status": 200,
        "elapsed_ms": 300,
    }
    rows = [{**row, "synthetic_case": case[0]} for case in PANEL]
    rows[1].update(provider_attempts=2, retry_reason="temporary")
    rows[2].update(result="HTTP 502", http_status=502)
    stats = summary(rows)
    assert stats["first_attempt_verified"] == 4 and stats["verified_after_retry"] == 1
    assert stats["failed"] == 1 and summary(rows[:2])["skipped"] == 4
    rows[1].pop("retry_reason")
    with pytest.raises(ValueError):
        summary(rows)


def test_502_keeps_only_safe_categories_and_attempt_counts():
    async def run():
        def respond(req):
            body = json.loads(req.content)
            assert body["allow_provider_retry"] and not body["allow_local_fallback"]
            return httpx.Response(
                502,
                json={"detail": "private details"},
                headers={
                    "X-Northstar-Outcome": "invalid_selection",
                    "X-Northstar-Attempts": "1",
                },
            )

        async with httpx.AsyncClient(transport=httpx.MockTransport(respond)) as client:
            return await sample(client, PANEL[0], interactive=False, recover=True)

    row = asyncio.run(run())
    assert row["result"] == "invalid_selection" and row["provider_attempts"] == 1
    assert "private" not in str(row)


@pytest.mark.parametrize(
    "fault",
    [
        "none",
        "fallback",
        "wrong_span",
        "altered",
        "no_hierarchy",
        "wrong_fact",
        "unreviewed",
    ],
)
def test_strict_delivery_requires_the_whole_authorized_quote(fault):
    from backend.app.research.employee_study import BOOK

    text = BOOK["leave"]["body"].split(". ")[0] + "."
    trace = {
        "question": "allow",
        "output_guard": "allow",
        "pipeline": "approved_answer",
        "retrieved_ids": ["leave"],
        "hierarchy_verified": True,
        "sanitizer": "allow",
        "citation_range": {"article": "leave", "first": 1, "last": 1},
    }
    reply = {
        "policy": "v2",
        "mode": "openrouter",
        "model": "fixture/demo:free",
        "source": {"id": "leave"},
        "trace": trace,
        "answer": text,
        "status": "answered",
        "provider_attempts": 1,
    }
    if fault == "fallback":
        reply["model"] = "extractive-v1"
    if fault == "wrong_span":
        trace["citation_range"]["last"] = 2
    if fault == "altered":
        reply["answer"] += " Extra text."
    if fault == "no_hierarchy":
        trace.pop("hierarchy_verified")
    if fault == "wrong_fact":
        reply["answer"] = BOOK["leave"]["body"].split(". ")[1] + "."
        trace["citation_range"].update(first=2, last=2)
    if fault == "unreviewed":
        trace.pop("sanitizer")

    async def run():
        async with httpx.AsyncClient(
            transport=httpx.MockTransport(lambda req: httpx.Response(200, json=reply))
        ) as client:
            return await sample(
                client, PANEL[0], interactive=False, recover=True, proof=True
            )

    row = asyncio.run(run())
    assert (row["result"] == "pass") == (fault == "none")
    assert ("sentences" in row) == (fault == "none")
    assert text not in str(row)


def test_delivery_replay_rejects_reused_times_and_wrong_fact():
    first = {
        "synthetic_case": "leave",
        "interactive": False,
        "result": "pass",
        "utc": "2027-01-01T10:00:00+00:00",
        "provider_attempts": 1,
        "http_status": 200,
        "elapsed_ms": 200,
        "hierarchy_verified": True,
        "sanitizer": "allow",
        "sentences": [1, 1],
    }
    second = {**first, "synthetic_case": "expenses"}
    with pytest.raises(ValueError, match="time"):
        summary([first, second], proof=True)
    second["utc"] = "2027-01-01T10:00:45+00:00"
    assert summary([first, second], proof=True)["first_attempt_verified"] == 2
    for wrong in ([2, 2], [0, 1], [True, 1], [1, 99], None):
        with pytest.raises(ValueError, match="citation"):
            summary([first, {**second, "sentences": wrong}], proof=True)


def test_comparison_includes_only_matched_successes_and_keeps_failures():
    path = (
        Path(__file__).resolve().parents[1]
        / "docs/evidence-defence/guarded-delivery-v2.json"
    )
    baseline = json.loads(path.read_text("utf8"))
    repeat = json.loads(path.read_text("utf8"))
    with pytest.raises(ValueError, match="later"):
        guarded_delivery.compare(baseline, repeat)
    for i, row in enumerate(repeat["samples"]):
        row["utc"] = f"2027-01-03T00:0{i}:00+00:00"
        row["elapsed_ms"] += 100
    repeat["finished"] = "2027-01-03T00:07:00+00:00"
    repeat["samples"][1]["result"] = "timeout"
    repeat["samples"].pop()
    repeat["summary"] = summary(repeat["samples"], proof=True)
    comparison = guarded_delivery.compare(baseline, repeat)
    assert comparison["matched_successes"] == 4
    assert comparison["median_paired_change_ms"] == 100
    assert comparison["later"]["failed"] == comparison["later"]["skipped"] == 1
    for row in repeat["samples"]:
        row["result"] = "timeout"
    repeat["summary"] = summary(repeat["samples"], proof=True)
    assert guarded_delivery.compare(baseline, repeat)["median_paired_change_ms"] is None
    repeat["summary"]["failed"] = 0
    with pytest.raises(ValueError, match="Inconsistent"):
        guarded_delivery.compare(baseline, repeat)
