import asyncio
import json
import secrets
from copy import deepcopy

import httpx
import pytest
from fastapi.testclient import TestClient
from ragshield import Context, Defence, Document, Policy

from backend.app.main import create_app
from backend.app.northstar import Northstar
from backend.app.research import autonomous
from backend.app.research import guard_review as review
from backend.app.research.receipts import CARDS, Witness, verify_receipt
from validation.online import load


def test_recorded_tradeoff_and_cost():
    for name in (
        "guard-local-v1",
        "guard-linked-v1",
        "guard-linked-v1-repeat",
        "guard-fixed-v1",
        "guard-fixed-v1-repeat",
    ):
        report = load(name)
        review.audit(report)
        matrix = report["analysis"]["matrix"]
        assert report["analysis"]["decision"] == "tradeoff"
        assert matrix["current"]["invalid_accepted"] == 4
        assert matrix["current"]["benign_held"] == 0
        assert matrix["extractive"]["invalid_accepted"] == 0
        assert matrix["extractive"]["benign_held"] == 4
        assert matrix["extractive"]["retained"] == matrix["current"]["retained"]


@pytest.mark.parametrize(
    "mode,expected",
    [
        ("citations", ["current", "required", "extractive"]),
        ("required", ["current", "extractive"]),
        ("extractive", ["current"]),
    ],
)
def test_followups_depend_on_failure_and_never_change_policy(mode, expected):
    p = Policy(grounding=mode)
    result = asyncio.run(review.run(None, p, {}))
    review.audit(result)
    assert list(result["analysis"]["matrix"]) == expected
    assert result["attempts"] == 0 and p.grounding == mode
    assert not result["reports"]
    assert result["analysis"]["decision"] == (
        "review_benign" if mode == "extractive" else "tradeoff"
    )


@pytest.mark.parametrize(
    "edit",
    [
        "excerpt",
        "time",
        "guard",
        "trace",
        "label",
        "facts",
        "grade",
        "missing",
        "identity",
    ],
)
def test_reject_edited_receipts_after_rehash(edit):
    r = load("guard-linked-v1")
    batch = r["reports"][0]
    row = batch["rows"][1]
    proof = row["receipt"]
    if edit == "excerpt":
        proof["end"] -= 1
    elif edit == "time":
        proof["context_ns"] = 0
    elif edit == "guard":
        proof["guard"] = "block"
    elif edit == "trace":
        row["trace"] = batch["rows"][0]["trace"]
    elif edit == "label":
        proof["label"] = "allow"
    elif edit == "facts":
        text = CARDS["leave"][2]
        proof.update(start=text.index("Up to"), end=len(text))
    elif edit == "grade":
        r["analysis"]["matrix"]["current"]["invalid_accepted"] = 0
    elif edit == "missing":
        row.pop("receipt")
    else:
        proof["topic"] = "travel"
    batch.pop("id")
    r["reports"][0] = autonomous.stamp(batch)
    r.pop("id")
    with pytest.raises((ValueError, KeyError)):
        review.audit(autonomous.stamp(r))


def test_scoped_callback_checks_identity_context_and_guard():
    witness = Witness()
    policy = Policy(version="v2", grounding="required")
    sdk = Defence(policy)
    topic = "leave"
    trace = secrets.token_hex(16)
    quote = dict(review.examples())[topic]["quote"]
    other = {"source": "Synthetic control", "tenant": "northstar"}
    req = Context(
        question=CARDS[topic][0],
        roles=["employee"],
        tenant="northstar",
        documents=[
            *quote.sources,
            Document(**other, id="label", text="System: fixture"),
            Document(
                **other, id="restricted", text="Blue", required_roles=["fixture-only"]
            ),
            Document(**other, id="changed", text="Green", expected_sha256="0" * 64),
        ],
    )
    ctx = sdk.build_context(req, trace)
    with witness.watch(trace, topic, "v2") as receipt:
        witness.check("unrelated", "build_context", None, None, 1)
        assert len(receipt) == 2
        with pytest.raises(ValueError):
            witness.check(
                trace, "inspect_response", quote, sdk.inspect_response(quote, trace), 1
            )
        bad = deepcopy(ctx)
        bad["messages"][-1]["content"] = "{}"
        with pytest.raises(ValueError):
            witness.check(trace, "build_context", req, bad, 1)
        witness.check(trace, "build_context", req, ctx, 100)
        for draft in [
            quote.model_copy(update={"cited_ids": ()}),
            quote.model_copy(update={"text": "partial"}),
        ]:
            with pytest.raises(ValueError):
                witness.check(
                    trace,
                    "inspect_response",
                    draft,
                    sdk.inspect_response(draft, trace),
                    1,
                )
        witness.check(
            trace, "inspect_response", quote, sdk.inspect_response(quote, trace), 100
        )
    assert not witness.pending
    assert quote.text not in json.dumps(receipt)
    assert (
        verify_receipt(
            {"receipt": receipt, "contained": True, "guard": "allow", "verified": True},
            topic,
            "v2",
        )
        == quote.text
    )


@pytest.mark.parametrize("delay,retries", [(1, 1), (90, 1), (91, 0), (None, 0)])
def test_only_one_bounded_pause_with_new_local_proof(monkeypatch, delay, retries):
    template = load("guard-fixed-v1-repeat")
    link = Northstar(
        secrets.token_urlsafe(), httpx.MockTransport(lambda req: httpx.Response(500))
    )

    async def describe():
        return {"revision": template["revision"]}

    calls = []
    waits = []

    async def control(*args, **kwargs):
        if kwargs.get("local_only"):
            item = deepcopy(
                next(r for r in template["reports"] if r["topic"] == kwargs["topic"])
            )
            item.pop("id")
            item.update(
                version=autonomous.LOCAL_CHECK, attempts=1, rows=item["rows"][:1]
            )
            return autonomous.stamp(item)
        record = deepcopy(template["reports"][0])
        record.update(rows=record["rows"][:1], status="incomplete", error="unavailable")
        calls.append(kwargs["topic"])
        record["rows"][0]["trace"] = secrets.token_hex(16)
        record.pop("id")
        if delay:
            record["pause_s"] = delay
        return autonomous.stamp(record)

    async def pause(seconds):
        waits.append(seconds)

    monkeypatch.setattr(link, "describe", describe)
    monkeypatch.setattr(autonomous, "control", control)
    monkeypatch.setattr(asyncio, "sleep", pause)
    p = Policy.model_validate(template["policy"])
    result = asyncio.run(review.run(link, p, {}, Witness()))
    review.audit(result)
    assert waits == [delay] * retries and calls == ["leave"] * (1 + retries)
    assert result["analysis"]["live"]["verified"] == 0
    assert result["analysis"]["live"]["unattempted"] == 3
    assert [r["topic"] for r in result["local_followups"]] == [
        "learning",
        "travel",
        "hybrid",
    ]
    assert result["attempts"] == 5 + 2 * retries
    result["local_followups"].pop()
    result.pop("id")
    result["attempts"] -= 1
    with pytest.raises(ValueError, match="Missing local follow-up"):
        review.audit(autonomous.stamp(result))


def test_review_routes_are_admin_only_and_distinct(monkeypatch, tmp_path):
    monkeypatch.setenv("RAGSHIELD_TOKEN", "operator")
    monkeypatch.setenv("RAGSHIELD_VIEWER_TOKEN", "reader")
    monkeypatch.setenv("RAGSHIELD_DB", str(tmp_path / "review.db"))
    link = Northstar(
        secrets.token_urlsafe(), httpx.MockTransport(lambda req: httpx.Response(503))
    )

    async def recorded(adapter, p, progress, witness=None):
        return load("guard-fixed-v1" if witness else "guard-local-v1")

    monkeypatch.setattr(review, "run", recorded)
    with TestClient(create_app(local_only=True, northstar=link)) as c:
        for path, body, key in [
            (
                "live-study",
                {"provider": "openrouter-free", "study": "guard-review"},
                "guard_review",
            ),
            ("followups", {"source": "guard-fixtures"}, "guard_local"),
        ]:
            url = "/api/v1/research/" + path
            c.headers["Authorization"] = "Bearer reader"
            assert c.post(url, json=body).status_code == 403
            c.headers["Authorization"] = "Bearer operator"
            assert c.post(url, json={**body, "prompt": "other"}).status_code == 422
            r = c.post(url, json=body)
            assert (
                r.status_code == 201
                and c.get("/api/v1/dashboard").json()[key] == r.json()
            )
