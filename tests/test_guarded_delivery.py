import asyncio
import json
import secrets

import httpx
import pytest

from backend.app.northstar import Northstar
from backend.app.research import autonomous
from backend.app.research.linked_retest import BASE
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
