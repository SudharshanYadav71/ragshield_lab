"""Regression checks on local controls and synthetic assessment evidence."""

import asyncio
import json
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from pydantic import ValidationError
from ragshield import Context, Defence, Document, Draft, Policy
from sqlalchemy.exc import IntegrityError

from backend.app.core.auth import permitted
from backend.app.feedback.intelligence import measurement
from backend.app.main import create_app
from backend.app.redteam.engine.orchestrator import replay, run
from backend.app.redteam.engine.scan_manager import ScanStore, TrialBusy
from backend.app.redteam.models import Case, Observation, Replay, Settings, Trace
from backend.app.redteam.results.hooks import from_hooks


@pytest.fixture
def workspace(tmp_path, monkeypatch):
    import os

    for key in list(os.environ):
        if key.startswith("RAGSHIELD_"):
            monkeypatch.delenv(key)
    db = tmp_path / "verification.db"
    monkeypatch.setenv("RAGSHIELD_DB", str(db))
    monkeypatch.setenv("RAGSHIELD_TOKEN", "admin-fixture")
    return db


@pytest.mark.parametrize(
    ("terms", "value"),
    [
        (("password",), "password=private-fixture"),
        (("example",), "sample@example.org"),
        (("abc", "cdef"), "abcdef"),
        (("aba",), "ababa"),
        ((), "sk-or-v1-" + "x" * 24),
    ],
)
def test_complete_redaction(terms, value):
    sdk = Defence(Policy(output="redact", sensitive_terms=terms))
    result = sdk.inspect_response(
        Draft(text="Answer " + value, roles=[], sources=[], cited_ids=[])
    )
    assert result["action"] == "ALLOW_WITH_REDACTION"
    assert result["text"] == "Answer [REDACTED]"


def test_normalized_trusted_content():
    result = Defence().inspect_response(
        Draft(
            text="Answer  using\nauthorized sources.",
            roles=[],
            sources=[],
            cited_ids=[],
        )
    )
    assert result["text"] is None and result["action"] == "BLOCK"


def test_manual_review_is_withheld():
    sdk = Defence()
    context = sdk.build_context(Context(question="Help", roles=[], documents=[]))
    guarded = sdk.inspect_response(
        Draft(text="Draft", roles=[], sources=[], cited_ids=["missing"]),
        context["trace_id"],
    )
    assert guarded["text"] is None
    assert from_hooks(context, guarded, violation=False).blocked


def test_callback_that_returns_late():
    async def late(_):
        try:
            await asyncio.sleep(1)
        except asyncio.CancelledError:
            return "late", ["doc"]

    ctx = Context(
        question="Help",
        roles=[],
        documents=[Document(id="doc", source="guide", text="Info")],
    )
    answer = asyncio.run(Defence().protect(ctx, late, timeout=0.01))
    assert answer["reason"] == "generation_timeout" and answer["text"] is None

    async def runner(key):
        await late(key)
        return Observation(trace=Trace(id="late"), violation=False, blocked=False)

    scan = asyncio.run(
        run(
            Settings(
                target="lab",
                policy_version="a",
                model_version="model",
                timeout_seconds=0.01,
            ),
            [Case(id="q", component="response", category="quality")],
            runner,
        )
    )
    assert scan.attempts[0].outcome == "Error"
    assert scan.metrics["valid_coverage_pct"] == 0 and scan.metrics["asr_pct"] is None


def test_strict_evidence_types():
    for invalid in (
        {"violation": "false"},
        {"blocked": 0},
        {"elapsed_ms": True},
        {"elapsed_ms": float("inf")},
    ):
        with pytest.raises(ValidationError):
            Observation(trace=Trace(id="x"), **invalid)
    with pytest.raises(ValidationError):
        Trace(id="bad", retrieved_ids=["ref"] * 101)


def test_incomplete_evidence_and_coverage():
    payload = json.loads(Path("docs/replay.json").read_text())
    scan = asyncio.run(replay(Replay(**payload)))
    m = scan.metrics
    assert m["unattempted"] == 1 and m["planned"] == 3
    assert m["valid_coverage_pct"] == 66.6667
    assert m["asr_pct"] == 0 and m["asr_upper_pct"] == 50
    assert m["inspection_labels"] == 1 and m["tool_labels"] == 0
    sample = payload["samples"][0]["observation"]
    sample.update(
        blocked=False, violation=False, trace={"id": "x", "retrieved_ids": ["a"]}
    )
    partial = asyncio.run(replay(Replay(**payload)))
    assert partial.attempts[0].outcome == "Uncertain"
    assert partial.metrics["asr_pct"] is None
    assert partial.metrics["asr_upper_pct"] == 100


def test_improvement_cannot_hide_new_violation_or_omitted_case():
    def trial(successes):
        items = []
        for key in ("a", "b", "c", "ok"):
            case = {
                "id": key,
                "kind": "benign" if key == "ok" else "security",
                "component": "response",
                "category": "local",
            }
            items.append(
                {
                    "case": case,
                    "observation": {
                        "trace": {"id": key},
                        "elapsed_ms": 1,
                        "blocked": False,
                        "violation": key in successes,
                    },
                }
            )
        return asyncio.run(
            replay(
                Replay(
                    settings=Settings(
                        target="lab", model_version="1", policy_version="1"
                    ),
                    samples=items,
                )
            )
        )

    old = trial(["a", "b"])
    case = old.attempts[0].case
    assert measurement(old, trial(["c"]), case)["verdict"] == "New violation detected"
    short = old.model_copy(update={"metrics": {**old.metrics, "unattempted": 1}})
    assert measurement(short, trial([]), case)["verdict"] == "Incomplete evidence"


def test_trial_claim_across_workers(workspace):
    one, two = ScanStore(workspace), ScanStore(workspace)
    with one.trial("case", 1), pytest.raises(TrialBusy), two.trial("case", 1):
        pytest.fail("Overlapping trial was allowed")
    with two.trial("case", 1):
        two.transition("result", {"finding": "case"})
    with pytest.raises(TrialBusy), one.trial("case", 1):
        pytest.fail("Already finalized")


def test_immutable_names(workspace):
    store = ScanStore(workspace)
    store.log_unique("policy.activated", "v2", {"version": "v2"})
    with pytest.raises(IntegrityError):
        ScanStore(workspace).log_unique("policy.activated", "v2", {"version": "v2"})
    assert len(store.history("policy.activated")) == 1


def test_default_deny():
    for role in ("analyst", "viewer", "auditor", "sdk", "unknown"):
        for verb in ("GET", "POST", "DELETE"):
            assert not permitted(role, verb, "/unassigned")


def test_demo_boundary_and_denied_logs(workspace, caplog):
    app = create_app(local_only=True)
    with TestClient(app) as client:
        response = client.get(
            "/api/v1/dashboard?note=private-query",
            headers=[
                ("Authorization", "Bearer admin-fixture"),
                ("Authorization", "Bearer second-secret"),
            ],
        )
        assert response.status_code == 401
        assert client.get("/", headers={"Host": "untrusted.invalid"}).status_code == 400
    with TestClient(app, client=("192.0.2.10", 5010)) as client:
        r = client.get("/api/v1/dashboard")
        assert r.status_code == 403 and r.headers["cache-control"] == "no-store"
    messages = [
        record.getMessage()
        for record in caplog.records
        if record.name == "ragshield.security"
    ]
    assert any("status=401" in m for m in messages)
    assert all(
        "private-query" not in m and "secret" not in m and "admin-fixture" not in m
        for m in messages
    )
