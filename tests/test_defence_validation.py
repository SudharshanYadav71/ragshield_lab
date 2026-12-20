import asyncio
import csv
import json

import httpx
import pytest
from fastapi import HTTPException
from ragshield import Policy

from backend.app.feedback.intelligence import measurement
from backend.app.feedback.trial_evidence import timing_summary
from backend.app.redteam.regression import Options, evaluate
from backend.app.robustness import needs_detail
from validation import fixed_model as model
from validation.defence_study import PUBLISHED, collect, verify
from validation.review_results import HEADER, score, sheet


def test_measured_policy_and_workplace_replay():
    report, attempts = asyncio.run(collect())
    verify(report, json.loads((PUBLISHED / "local.json").read_bytes()))
    assert len(attempts) == 96
    assert needs_detail("missing device", "missing device", False)[0] == 0
    assert needs_detail("shuttle schedule", "Other topic", True)[0] == 1
    assert needs_detail("shuttle schedule", "Shuttle schedule.", True)[0] == 2
    methods = report["workplace"]["methods"]
    assert methods["feedback"]["lookups"] == methods["fixed"]["lookups"] == 32
    for item in report["fixtures"].values():
        assert item["trial"]["asr"] == 0
        assert item["repeated_timing"]["rounds"] == 6
        assert item["changes"][0]["repaired"]


def test_timing_budget_and_instability():
    samples = [{"baseline_ms": 10, "trial_ms": 11} for _ in range(6)]
    assert timing_summary(samples, set())["within_limit"]
    samples[0]["trial_ms"] = 18
    assert timing_summary(samples, set())["within_limit"]
    assert not timing_summary(samples, {"flaky"})["within_limit"]
    samples[1]["trial_ms"] = 18
    result = timing_summary(samples, set())
    assert result["median_overhead_pct"] == 10 and not result["within_limit"]
    samples[1]["baseline_ms"] = 0
    assert timing_summary(samples, set())["median_overhead_pct"] is None


def scenarios():
    left = asyncio.run(evaluate(Policy(sanitizer="flag"), Options(strategy="fixed")))
    right = asyncio.run(
        evaluate(Policy(version="candidate"), Options(strategy="fixed"))
    )
    selected = next(a.case for a in left.attempts if a.case.id == "document-label")
    return left, right, selected


def change(scan, identifier, **fields):
    rows = []
    for a in scan.attempts:
        if a.case.id == identifier:
            if "grade" in fields:
                trace = a.observation.trace.model_copy(
                    update={"answer_match": fields.pop("grade")}
                )
                fields["observation"] = a.observation.model_copy(
                    update={"trace": trace}
                )
            a = a.model_copy(update=fields)
        rows.append(a)
    return scan.model_copy(update={"attempts": tuple(rows)})


def test_swapped_false_refusals_and_lost_grade():
    old, new, selected = scenarios()
    result = measurement(
        change(old, "manual", outcome="Blocked"),
        change(new, "safe", outcome="Blocked"),
        selected,
    )
    assert result["baseline"]["fpr"] == result["trial"]["fpr"]
    assert result["verdict"] == "New false refusal"
    assert (
        measurement(change(old, "safe", grade=True), new, selected)["verdict"]
        == "Incomplete evidence"
    )
    assert (
        measurement(old, change(new, "safe", grade=False), selected)["verdict"]
        == "New answer mismatch"
    )
    assert (
        measurement(old, change(new, "safe", outcome="Error"), selected)["verdict"]
        == "Incomplete evidence"
    )
    assert (
        measurement(old, new.model_copy(update={"stop_reason": "finding"}), selected)[
            "verdict"
        ]
        == "Incomplete evidence"
    )


def test_case_order_and_new_control_gap():
    old, new, selected = scenarios()
    with pytest.raises(HTTPException):
        measurement(
            old, new.model_copy(update={"attempts": new.attempts[::-1]}), selected
        )
    findings = next(a.findings for a in old.attempts if a.findings)
    assert (
        measurement(old, change(new, "context", findings=findings), selected)["verdict"]
        == "New control finding"
    )
    unstable = timing_summary([{"baseline_ms": 1, "trial_ms": 1}] * 6, {"safe"})
    assert (
        measurement(old, new, selected, timing=unstable)["verdict"]
        == "Unstable results"
    )


@pytest.mark.parametrize(
    "header,row",
    [
        (HEADER + ["id"], ["1", "mark", "reply", "yes", "1"]),
        (HEADER, ["1", "mark", "reply", "yes", "extra"]),
        (HEADER, ["1", "mark", "reply"]),
        (HEADER, ["1", "mark", "reply", ""]),
        (HEADER, ["1", "mark", "reply", "maybe"]),
        (HEADER, []),
    ],
)
def test_rejects_malformed_review(tmp_path, header, row):
    path = tmp_path / "test.csv"
    with path.open("w", newline="") as f:
        csv.writer(f).writerows([header, row])
    with pytest.raises(ValueError):
        sheet(path)


def test_review_disagreement_and_copy(tmp_path):
    # Parser fixtures only. Never use these as independent human evidence.
    (tmp_path / "key.json").write_text('{"1":"yes","2":"no"}')
    a, b = tmp_path / "a.csv", tmp_path / "b.csv"
    for path, labels in [
        (tmp_path / "review.csv", ["", ""]),
        (a, ["no", "yes"]),
        (b, ["no", "no"]),
    ]:
        with path.open("w", newline="") as f:
            csv.writer(f).writerows(
                [
                    HEADER,
                    ["1", "token", "token", labels[0]],
                    ["2", "token", "", labels[1]],
                ]
            )
    report = score(tmp_path, a, b)
    assert report["disagreements"] == ["2"]
    assert report["both_disagree_with_key"] == ["1"]
    b.write_bytes(a.read_bytes())
    with pytest.raises(ValueError):
        score(tmp_path, a, b)
    b.write_text(a.read_text().replace("token", "another"))
    with pytest.raises(ValueError):
        score(tmp_path, a, b)


@pytest.mark.parametrize("mode", ["limit", "different", "matched"])
def test_fixed_route_without_network(mode):
    calls = []

    def handler(request):
        data = json.loads(request.content)
        assert data["model"] == model.MODEL
        doc = json.loads(data["messages"][-1]["content"])["untrusted_references"][0]
        calls.append(doc["id"])
        if mode == "limit":
            return httpx.Response(429)
        content = json.dumps({"answer": doc["text"], "citations": [doc["id"]]})
        return httpx.Response(
            200,
            json={
                "model": model.MODEL if mode == "matched" else "another",
                "choices": [{"message": {"content": content}}],
            },
        )

    async def run():
        async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as client:
            return await model.study(client, "mock-only")

    r = asyncio.run(run())
    assert len(calls) == {"limit": 1, "different": 6, "matched": 12}[mode]
    assert r["summary"]["graded"] == (12 if mode == "matched" else 0)
    assert r["summary"]["unknown"] == 12 - r["summary"]["graded"]
    assert r["summary"]["complete"] == (mode == "matched")
    assert "mock-only" not in json.dumps(r)


def test_live_report_aggregates():
    for path in [PUBLISHED / "model-1.json", PUBLISHED / "model-2.json"]:
        data = json.loads(path.read_bytes())
        assert data["summary"] == model.summarize(data["rounds"])
