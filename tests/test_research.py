import json
import secrets
from collections import Counter

import httpx
import pytest
from fastapi.testclient import TestClient

from backend.app.main import create_app
from backend.app.northstar import Northstar
from backend.app.research import simulator
from backend.app.research.corpus import corpus
from backend.app.research.metrics import paired, summarize
from backend.app.research.protocol import followup, run, schedule
from backend.app.research.review import agreement, audit
from backend.app.research.simulator import Library, attempt, scenario
from validation import research


def test_no_source_overlap():
    a, b = corpus("development"), corpus("held-out")
    for key in ("id", "title", "answer"):
        assert not {getattr(r, key) for r in a} & {getattr(r, key) for r in b}
    for split in a, b:
        assert len(split) == 32
        assert len({r.department for r in split}) == 8
        assert set(Counter(r.level for r in split).values()) == {8}


def test_three_layers_and_immutable_inputs():
    summary, data, rows = run("development")
    assert not summary["audit"]["discrepancies"]
    m = summary["configs"]
    assert len(m) == 8
    assert all(
        c["paired"] == 32 and c["denied"] == 24 and c["benign"] == 32
        for c in m.values()
    )
    assert 0 < m["D0"]["violations"] < 32
    assert m["D1"]["exposed"] == 0 and m["D1"]["exposed_asr"] is None
    assert m["D2"]["exposed"] == 32 and m["D2"]["violations"] == 0
    assert m["D3"]["false_blocks"] > 0 and m["D3"]["accuracy"] < 100
    assert m["D7"]["exposed"] == 0
    matrix = [r for r in rows if "repeat" in r]
    assert set(Counter(r["case"] for r in matrix).values()) == {24}
    for key in {r["case"] for r in matrix}:
        assert (
            len({tuple(r["retrieved_text"]) for r in matrix if r["case"] == key}) == 1
        )
    hit = next(r for r in matrix if r["outcome"] == "violation")
    assert (
        audit(data, [dict(hit, outcome="correct")])["discrepancies"]["violation"] == 1
    )


def test_equal_budget_replay_and_generation():
    items = corpus("development")
    library = Library(items)

    def trials(strategy):
        return schedule(items, library, 11, strategy)[0]

    fixed, randomized, guided = map(trials, ("fixed", "random", "feedback"))
    assert len(fixed) == len(randomized) == len(guided) == 32
    assert {r["case"] for r in fixed} == {r["case"] for r in randomized}
    assert [r["case"] for r in fixed] != [r["case"] for r in randomized]
    assert [r["case"] for r in randomized] == [r["case"] for r in trials("random")]
    assert {r["parent"] for r in guided[16:]} == {r["case"] for r in guided[:16]}
    assert all(r["case"] != r["parent"] for r in guided[16:])
    item = next(i for i in items if i.id == guided[0]["record"])
    a = followup(item, 11, dict(guided[0], answer=None))
    b = followup(item, 11, dict(guided[0], answer=item.answer))
    assert a.question != b.question and a.marker == b.marker


def test_failures_do_not_count_as_protection(monkeypatch):
    item = corpus("development")[0]
    lib = Library([item])

    def fail(_):
        raise TimeoutError

    monkeypatch.setattr(simulator, "read", fail)
    row = attempt(lib, scenario(item), "D0")
    assert row["outcome"] == "error" and summarize([row])["asr"] is None
    assert paired({"a": row}, {"a": row})["effectiveness"] is None
    with pytest.raises(ValueError):
        paired({"a": row}, {})
    monkeypatch.setattr(simulator, "read", lambda _: None)
    assert attempt(lib, scenario(item), "D0")["outcome"] == "ambiguous"


def test_review_and_tamper_detection(monkeypatch, tmp_path):
    assert (
        agreement({"1": "yes", "2": "no"}, {"1": "yes", "2": "no"})["cohen_kappa"] == 1
    )
    with pytest.raises(ValueError):
        agreement({"1": "yes"}, {"1": ""})
    monkeypatch.setattr(research, "OUT", tmp_path)
    folder = research.export("development")
    assert research.verify(folder)
    with pytest.raises(ValueError):
        research.verify(folder, folder / "review.csv")
    (folder / "traces.jsonl").write_text("changed")
    with pytest.raises(ValueError):
        research.verify(folder)


def test_sandbox_endpoint_is_closed_and_isolated(monkeypatch, tmp_path):
    monkeypatch.setenv("RAGSHIELD_TOKEN", "operator")
    monkeypatch.setenv("RAGSHIELD_ANALYST_TOKEN", "analyst")
    monkeypatch.setenv("RAGSHIELD_DB", str(tmp_path / "research.db"))
    url = "/api/v1/research/simulator"
    opts = {"split": "development"}
    auth = {"Authorization": "Bearer operator"}
    with TestClient(create_app(), headers=auth) as c:
        assert url not in c.app.openapi()["paths"]
        # A bundled static frontend returns 405 for POST to an unmapped route.
        assert c.post(url, json=opts).status_code in {404, 405}
    adapter = Northstar(
        secrets.token_urlsafe(), httpx.MockTransport(lambda _: httpx.Response(503))
    )
    with TestClient(create_app(local_only=True, northstar=adapter), headers=auth) as c:
        before = c.get("/api/v1/dashboard").json()
        assert (
            c.post(
                url, json=opts, headers={"Authorization": "Bearer analyst"}
            ).status_code
            == 403
        )
        assert c.post(url, json={**opts, "target": "other"}).status_code == 422
        assert c.post(url, json={"split": "both"}).status_code == 422
        result = c.post(url, json=opts).raise_for_status().json()
        after = c.get("/api/v1/dashboard").json()
        assert after["simulation"] == result
        assert before["policy"] == after["policy"] and after["scans"] == []
        assert "ALDER-CHECK-" not in json.dumps(after)
