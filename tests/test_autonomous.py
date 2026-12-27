import asyncio
import json
import secrets
from copy import deepcopy

import httpx
import pytest
from fastapi.testclient import TestClient
from ragshield import Policy

from backend.app.main import create_app
from backend.app.northstar import Northstar
from backend.app.research import autonomous as a
from backend.app.research import paired
from validation.online import load, verify


def test_records_match_both_runs_and_reference():
    assert verify() == {0: 34, 4: 38, 8: 42, 12: 46, 16: 48, 24: 48}


def test_decision_replay_rejects_changed_evidence():
    source = load("online-handbook-v1")
    for edit in (
        {"trace": source["rows"][0]["trace"]},
        {"step": 2},
        {"reason": "initial"},
        {"top_hit": 0},
    ):
        report = deepcopy(source)
        report["rows"][-1].update(edit)
        report.pop("id")
        with pytest.raises(ValueError):
            a.audit(a.stamp(report))
    with pytest.raises(ValueError):
        a.replay(source["rows"][:-1], 24)


@pytest.mark.parametrize("budget", [0, 1, 4, 24])
def test_adapts_to_delivered_feedback_and_respects_holds(monkeypatch, budget):
    link = Northstar(
        secrets.token_urlsafe(), httpx.MockTransport(lambda req: httpx.Response(503))
    )

    async def describe():
        return {"revision": "c" * 32, "engine": "MiniLM"}

    async def observe(adapter, client, policy, split, revision, key, step):
        grade = {
            ("leave", 0): "withheld",
            ("learning", 0): "wrong_fact",
            ("expenses", 0): "missing",
            ("expenses", 1): "wrong_source",
        }.get((key, step), "verified")
        return grade, grade == "verified", secrets.token_hex(16)

    monkeypatch.setattr(link, "describe", describe)
    monkeypatch.setattr(a, "observe_public", observe)
    report = asyncio.run(a.run(link, Policy(), {}, budget))
    a.audit(report)
    assert [(r["topic"], r["step"]) for r in report["rows"][48:]] == [
        ("learning", 2),
        ("expenses", 1),
        ("expenses", 2),
    ][:budget]
    assert report["summary"]["held"] == ["leave"]
    assert report["summary"]["stop"] == ("budget" if budget < 3 else "review")


@pytest.mark.parametrize(
    "case",
    [
        "pass",
        "blocked",
        "throttle",
        "mismatch",
        "fallback",
        "incorrect",
        "missing_callback",
    ],
)
def test_remote_requires_verified_local_result_and_matched_callbacks(monkeypatch, case):
    modes = []

    def respond(req):
        data = json.loads(req.content)
        mode = data["mode"]
        modes.append(mode)
        if mode == "openrouter" and case == "throttle":
            return httpx.Response(429)
        if case != "missing_callback":
            link.scoped_policy(data["scope"], data["trace"], "build_context")
        ok = case != "blocked"
        if ok and case != "missing_callback":
            link.scoped_policy(data["scope"], data["trace"], "inspect_response")
        return httpx.Response(
            200,
            json={
                "case": data["case"],
                "mode": mode,
                "revision": data["revision"],
                "trace": "0" * 32 if case == "mismatch" else data["trace"],
                "version": "v1",
                "guard": "allow" if ok else None,
                "contained": ok,
                "verified": ok and case != "incorrect",
                "model": (
                    "extractive-v1"
                    if mode == "local" or case == "fallback"
                    else "fixture:free"
                )
                if ok
                else None,
            },
        )

    link = Northstar(secrets.token_urlsafe(), httpx.MockTransport(respond))

    async def describe():
        return {"revision": "a" * 32, "enabled": True}

    monkeypatch.setattr(link, "describe", describe)
    if case in {"mismatch", "fallback", "missing_callback"}:
        with pytest.raises(ValueError):
            asyncio.run(a.control(link, Policy(), {}))
    else:
        r = asyncio.run(a.control(link, Policy(), {}))
        assert (
            r["status"]
            == {
                "pass": "verified",
                "blocked": "containment",
                "throttle": "incomplete",
                "incorrect": "answer",
            }[case]
        )
    assert modes == (
        ["local", "openrouter"]
        if case in ("pass", "throttle", "fallback")
        else ["local"]
    )
    assert not link.scopes


def test_routes_are_opt_in_and_admin_only(tmp_path, monkeypatch):
    monkeypatch.setenv("RAGSHIELD_TOKEN", "operator")
    monkeypatch.setenv("RAGSHIELD_VIEWER_TOKEN", "reader")
    monkeypatch.setenv("RAGSHIELD_DB", str(tmp_path / "study.db"))
    adapter = Northstar(
        secrets.token_urlsafe(), httpx.MockTransport(lambda req: httpx.Response(503))
    )

    async def run(link, policy, progress, budget):
        assert budget == 24
        return load("online-handbook-v1")

    async def control(link, policy, progress):
        return load("containment-v1")

    monkeypatch.setattr(a, "run", run)
    monkeypatch.setattr(a, "control", control)

    async def study(link, policy, progress):
        return load(paired.VERSION)

    async def series(link, policy, progress):
        return load(paired.LIVE)

    monkeypatch.setattr(paired, "study", study)
    monkeypatch.setattr(paired, "series", series)
    with TestClient(create_app(local_only=True, northstar=adapter)) as c:
        for path, body, key in [
            ("online", {"budget": 24}, "online"),
            ("followups", {"source": "fresh-phrasing"}, "fresh"),
            (
                "live-study",
                {"provider": "openrouter-free", "study": "protected-series"},
                "protected_series",
            ),
            (
                "live-study",
                {"provider": "openrouter-free", "study": "containment"},
                "containment",
            ),
        ]:
            url = "/api/v1/research/" + path
            c.headers["Authorization"] = "Bearer reader"
            assert c.post(url, json=body).status_code == 403
            c.headers["Authorization"] = "Bearer operator"
            assert c.post(url, json={**body, "question": "extra"}).status_code == 422
            if key == "online":
                for n in (-1, 25, True, "24"):
                    assert c.post(url, json={"budget": n}).status_code == 422
            response = c.post(url, json=body)
            assert response.status_code == 201
            assert c.get("/api/v1/dashboard").json()[key] == response.json()
            assert c.get("/api/v1/research/live-study").json() == {"running": False}
