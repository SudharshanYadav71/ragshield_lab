import json
import secrets
from collections import Counter
from copy import deepcopy
from itertools import pairwise

import httpx
import pytest
from fastapi.testclient import TestClient

from backend.app.main import create_app
from backend.app.northstar import CASES, Northstar
from backend.app.research import answer_study as study
from backend.app.research.balanced import orders
from validation.answer_study import audit, published


def test_order_balance():
    rows = orders()
    assert len(rows) == 8
    assert all(len(set(column)) == 8 for column in zip(*rows))
    adjacent = Counter(pair for row in rows for pair in pairwise(row))
    assert len(adjacent) == 56 and set(adjacent.values()) == {1}


def test_guidance_uses_only_prior_feedback_and_counts_regressions():
    keys = study.TOPICS["development"]
    cells = {k: ["verified"] * 3 for k in keys}
    assert study.schedule(keys, cells) == []
    cells["leave"] = ["verified", "verified", "wrong_source"]
    cells["expenses"] = ["missing", "missing", "verified"]
    cells["parking"] = ["wrong_fact", "missing", "verified"]
    assert study.schedule(keys, cells) == [
        ("parking", 2),
        ("expenses", 1),
        ("expenses", 2),
    ]
    result = study.compare("development", cells)["methods"]
    assert result["fixed"]["regressed"] == ["leave"]
    assert result["guided"]["wins"] == ["leave", "parking"]
    assert result["guided"]["sign_p"] == 0.5
    unresolved = {k: ["missing"] * 3 for k in keys}
    assert study.schedule(keys, unresolved) == [(k, 1) for k in keys[:8]]


@pytest.mark.parametrize("split", study.TOPICS)
def test_archive(split):
    assert set(study.TOPICS["development"]).isdisjoint(study.TOPICS["held-out"])
    saved = published(split)
    for mutate in (
        lambda d: d["sdk"]["times_ns"]["D0"].pop(),
        lambda d: d["sdk"]["rows"]["D7"].update({"fpr": 99}),
        lambda d: d["public"]["cells"].pop(study.TOPICS[split][0]),
        lambda d: d["public"]["methods"]["guided"]["trace"].append({}),
    ):
        broken = deepcopy(saved)
        mutate(broken)
        with pytest.raises(ValueError):
            audit(broken, split)


def test_public_endpoint_and_incomplete_evidence(monkeypatch, tmp_path):
    monkeypatch.setenv("RAGSHIELD_TOKEN", "operator")
    monkeypatch.setenv("RAGSHIELD_VIEWER_TOKEN", "readonly")
    monkeypatch.setenv("RAGSHIELD_DB", str(tmp_path / "study.db"))
    calls = []
    invalid = False

    async def respond(req):
        if req.url.path == "/internal/catalog":
            return httpx.Response(
                200,
                json={
                    "enabled": False,
                    "cases": [c.id for c in CASES],
                    "engine": "LSA",
                    "revision": "c" * 32,
                },
            )
        assert req.url.path == "/internal/public-study"
        payload = json.loads(req.content)
        assert payload.pop("mode") == "local"
        token = payload.pop("scope")
        trace = payload["trace"]
        policy = link.scoped_policy(token, trace, "build_context")
        key, step = payload["case"], payload["step"]
        calls.append((key, step))
        missing = key == "parking" and step == 0
        if not missing and not invalid:
            link.scoped_policy(token, trace, "inspect_response")
        return httpx.Response(
            200,
            json={
                **payload,
                "guarded": not missing,
                "version": policy.version,
                "state": "missing" if missing else "verified",
            },
        )

    link = Northstar(secrets.token_urlsafe(), httpx.MockTransport(respond))
    monkeypatch.setattr(study, "measure", lambda split: {"split": split})
    url = "/api/v1/research/paired-study"
    body = {"split": "development"}
    with TestClient(create_app(northstar=link, local_only=True)) as client:
        client.headers["Authorization"] = "Bearer readonly"
        assert client.post(url, json=body).status_code == 403
        client.headers["Authorization"] = "Bearer operator"
        assert client.post(url, json={**body, "question": "extra"}).status_code == 422
        assert not calls
        result = client.post(url, json=body)
        assert result.status_code == 201
        assert len(set(calls)) == len(calls) == 36
        assert calls[12] == ("parking", 1)
        assert result.json()["public"]["methods"]["guided"]["recovered"] == ["parking"]
        invalid = True
        assert client.post(url, json=body).status_code == 503
        assert not link.scopes
        saved = client.get("/api/v1/dashboard").json()["paired_study"]
        assert saved == result.json()
