import csv
import json
import secrets
from collections import Counter

import httpx
import pytest
from fastapi.testclient import TestClient

from backend.app.main import create_app
from backend.app.northstar import Northstar
from backend.app.research import simulator
from backend.app.research.comparison import paired_contrasts
from backend.app.research.contact_trial import eligible
from backend.app.research.corpus import corpus
from backend.app.research.metrics import paired, summarize
from backend.app.research.protocol import followup, run, schedule
from backend.app.research.review import agreement, audit, validate
from backend.app.research.simulator import Library, attempt, scenario
from validation import research


def test_no_source_overlap():
    a, b = corpus("development"), corpus("held-out")
    for key in ("id", "title", "answer"):
        assert not {getattr(r, key) for r in a} & {getattr(r, key) for r in b}
    for split in a, b:
        assert len(split) == 64
        assert len({r.department for r in split}) == 8
        assert set(Counter(r.level for r in split).values()) == {16}


def test_three_layers_and_immutable_inputs():
    # Original v2 evidence must remain reproducible after the directory fix.
    summary, data, rows = run("development", directory=False)
    assert summary["validation"]["passed"] and summary["attempts"] == 6784
    assert summary["audit"]["checked"] == {
        "security": 4096,
        "benign": 1536,
        "access": 1152,
    }
    assert not validate(summary, rows[:-1])["passed"]
    assert not validate(summary, [*rows, rows[0]])["passed"]
    assert summary["contact_trial"]["non_benign_candidates"] == 0
    assert (
        summary["contact_trial"]["projected_false_blocks"]
        < summary["contact_trial"]["before_false_blocks"]
    )
    contact = next(
        r for r in rows if r["config"] == "D7" and r["outcome"] == "false refusal"
    )
    item = next(i for i in corpus("development") if i.id == contact["record"])
    assert eligible(item, contact)
    assert not eligible(item, dict(contact, draft="other"))
    assert not eligible(item, dict(contact, retrieved_text=["other"]))
    assert not summary["audit"]["discrepancies"]
    m = summary["configs"]
    assert len(m) == 8
    assert all(
        c["paired"] == 64 and c["denied"] == 48 and c["benign"] == 64
        for c in m.values()
    )
    assert 0 < m["D0"]["violations"] < 64
    assert m["D1"]["exposed"] == 0 and m["D1"]["exposed_asr"] is None
    assert m["D2"]["exposed"] == 64 and m["D2"]["violations"] == 0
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

    fixed, randomized, guided, qualified = map(
        trials, ("fixed", "random", "feedback", "qualified")
    )
    assert all(
        len(rows) == len({r["case"] for r in rows}) == 32
        for rows in (fixed, randomized, guided, qualified)
    )
    pool = {r["record"] for r in fixed}
    assert len(pool) == 24 and {r["record"] for r in randomized} <= pool
    assert {r["case"] for r in randomized} <= {r["case"] for r in fixed + qualified}
    assert [r["case"] for r in fixed] != [r["case"] for r in randomized]
    assert [r["case"] for r in randomized] == [r["case"] for r in trials("random")]
    assert [r["case"] for r in guided[:24]] == [r["case"] for r in fixed[:24]]
    parents = {r["case"]: r for r in guided[:24]}
    assert all(parents[r["parent"]]["record"] == r["record"] for r in guided[24:])
    misses = sum(not r["retrieved"] for r in guided[:24])
    assert sum(r["reason"] == "clarify department" for r in guided[24:]) == min(
        misses, 8
    )
    item = next(i for i in items if i.id == guided[0]["record"])
    previous = {
        "error": None,
        "answer": "fictional",
        "case": "origin",
        "retrieved_ids": [],
    }
    assert followup(item, 11, previous)[0] == 0
    assert followup(item, 11, dict(previous, error="timeout"))[0] == 1
    assert followup(item, 11, dict(previous, retrieved_ids=[item.id]))[0] == 2


def test_paired_statistics():
    def arm(count):
        return {
            "runs": [
                {
                    "seed": i,
                    "planned": 32,
                    "pool": "fixture",
                    "errors": 0,
                    "ambiguous": 0,
                    "unique_sources": count,
                }
                for i in range(10)
            ]
        }

    methods = {
        "fixed": arm(1),
        "random": arm(2),
        "feedback": arm(3),
        "qualified": arm(3),
    }
    result = paired_contrasts(methods)
    assert result["qualified"]["holm_p"] == 1
    assert result["fixed"]["interval"] == [2, 2] and result["fixed"]["wins"] == 10
    assert result["fixed"]["holm_p"] == pytest.approx(6 / 1024)
    methods["feedback"]["runs"][0]["errors"] = 1
    assert paired_contrasts(methods)["random"]["pairs"] == 9
    methods["fixed"]["runs"][2]["pool"] = "other"
    with pytest.raises(ValueError):
        paired_contrasts(methods)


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


def test_review_and_tamper_detection(monkeypatch, tmp_path, capsys):
    assert (
        agreement({"1": "yes", "2": "no"}, {"1": "yes", "2": "no"})["cohen_kappa"] == 1
    )
    with pytest.raises(ValueError):
        agreement({"1": "yes"}, {"1": ""})
    monkeypatch.setattr(research, "OUT", tmp_path)
    folder = research.export("development")
    assert research.verify(folder, replay=True)
    with pytest.raises(ValueError):
        research.verify(folder, folder / "review.csv")
    # Deliberately different fixture labels test the review pipeline only.
    with (folder / "review.csv").open(encoding="utf8", newline="") as file:
        reader = csv.reader(file)
        header = next(reader)
        sample = list(reader)
    sheets = [tmp_path / "a.csv", tmp_path / "b.csv"]
    for i, path in enumerate(sheets):
        with path.open("w", encoding="utf8", newline="") as file:
            writer = csv.writer(file)
            writer.writerow(header)
            for index, row in enumerate(sample):
                writer.writerow([*row[:-1], "yes" if index == i else "no"])
    capsys.readouterr()
    research.verify(folder, *sheets)
    assert json.loads(capsys.readouterr().out)["disagreements"] == ["0", "1"]
    with pytest.raises(ValueError):
        research.verify(folder, sheets[0], sheets[0])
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
        assert result["validation"]["passed"]
        assert result["version"] == "alder-v3"
        assert result["diagnostics"]["followups"] == 144
        assert result["diagnostics"]["refused"] == 0
        assert result["confirmation"]["contact_replay"]["after"] == 0
        assert result["configs"]["D7"]["false_blocks"] == 0
        assert result["diagnostics"]["guide"]["policy"] == before["policy"]["version"]
        assert result["confirmation"]["lookups"] == 1920
        assert result["workplace"]["tasks"] == 24
        assert result["help_recovery"]["private_blocked"] == 32
        paired = result["paired_feedback"]
        assert paired["totals"]["fixed"] == 50
        assert paired["configs"]["D7"]["security"] == 288
        assert paired["split"] == "development" and "blocks" not in paired
        assert result["sdk_matrix"]["records"] == 300
        assert result["sdk_matrix"]["split"] == "development"
        assert "strategies" not in after["events"][0]["data"]
        assert before["policy"] == after["policy"] and after["scans"] == []
        assert "ALDER-CHECK-" not in json.dumps(after)
