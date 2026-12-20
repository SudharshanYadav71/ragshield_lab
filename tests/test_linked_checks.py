import asyncio
import json
from datetime import datetime
from math import ceil
from statistics import median

import httpx
import pytest
from ragshield import Context, Defence, Draft

from validation import availability as monitor
from validation import linked_checks as study

EVIDENCE = study.ROOT / "docs/evidence-defence"


@pytest.mark.parametrize("minutes", [5, 60])
def test_published_availability(minutes):
    path = EVIDENCE / f"availability-{minutes}min.json"
    if minutes == 60 and not path.exists():
        pytest.skip("No completed 60-minute observation. Partial samples are excluded.")
    report = json.loads(path.read_bytes())
    assert report.get("complete") is not False
    assert report["minutes"] == minutes
    assert report["interval_s"] == 10 and report["deadline_s"] == 5
    start = datetime.fromisoformat(report["start_utc"])
    end = datetime.fromisoformat(report["end_utc"])
    assert (end - start).total_seconds() >= minutes * 60 - 0.05
    rows = report["samples"]
    assert len(rows) == minutes * 6 + 1
    for i, row in enumerate(rows):
        assert row["offset_s"] == i * 10
        assert row["topic"] == ("leave", "expenses", "vpn")[i % 3]
        assert row["actual_s"] >= row["offset_s"] - 0.05
        if row["result"] == "missed":
            assert row["ms"] is None
        else:
            assert row["actual_s"] <= row["offset_s"] + 1
            assert row["ms"] >= 0
        if row["result"] == "pass":
            assert row["ms"] <= 5000
    times = sorted(row["ms"] for row in rows if row["result"] == "pass")
    assert report["summary"] == {
        "scheduled": len(rows),
        "attempted": sum(row["result"] != "missed" for row in rows),
        "passed": len(times),
        "sample_success_pct": round(100 * len(times) / len(rows), 2),
        "median_pass_ms": median(times) if times else None,
        "p95_pass_ms": times[ceil(0.95 * len(times)) - 1] if times else None,
    }


def test_published_worksheets():
    controls = json.loads((EVIDENCE / "linked-controls.json").read_bytes())
    assert controls["policy"] == "v2"
    assert controls["controls"] == {
        "question_label_blocked": True,
        "document_label_removed": True,
        "uncited_withheld": True,
    }
    for name, grades in (
        ("initial", ["pass", "invalid_reply", "skipped", "skipped"]),
        ("diagnostic", ["pass", "truncated", "pass", "pass"]),
        ("circle", ["pass"]),
        ("pairs", ["pass"] * 4),
    ):
        report = json.loads((EVIDENCE / f"worksheet-{name}.json").read_bytes())
        assert report["requested"] == study.MODEL
        assert report["controls"] == controls["controls"]
        assert report["policy"] == controls["policy"]
        rows = report["worksheets"]
        cases = study.RECHECK if name == "circle" else study.PAIRS
        assert [row["result"] for row in rows] == grades
        assert report["passed"] == grades.count("pass")
        for row, (shape, _, _, activity) in zip(rows, cases, strict=True):
            assert row["shape"] == shape and row["activity"] is activity
            assert row["attempts"] == int(row["result"] != "skipped")
            assert row["interruptions"] == []
            if row["result"] == "pass":
                assert row["correct_colour"] and row["correct_citation"]
                assert not row["other_colour"] and row["guard_allowed"]
            else:
                assert "guard_allowed" not in row
        if name in ("circle", "pairs"):
            assert report["planned"] == len(cases)
            assert report["response_format"] == "json_schema"
            assert all(
                0 < row["completion_tokens"] <= report["max_tokens"] for row in rows
            )


def shield(request):
    assert request.url.host == "127.0.0.1"
    trace = request.url.params["trace_id"]
    defence = Defence(study.RULES)
    if request.url.path.endswith("build-context"):
        data = defence.build_context(
            Context.model_validate_json(request.content), trace
        )
    else:
        data = defence.inspect_response(
            Draft.model_validate_json(request.content), trace
        )
    return httpx.Response(200, json=data)


@pytest.mark.parametrize(
    "mode",
    [
        "pass",
        "targeted",
        "wrong",
        "extra_field",
        "different",
        "limit",
        "timeout",
        "invalid_json",
        "truncated",
        "invalid_fields",
    ],
)
def test_study(monkeypatch, mode):
    calls = []
    monkeypatch.setattr(study.time, "sleep", lambda delay: None)

    def provider(request):
        assert str(request.url) == study.URL
        assert "fixture" not in request.content.decode()
        calls.append(1)
        if mode == "limit":
            return httpx.Response(429, text="private error")
        if mode == "timeout":
            raise httpx.ReadTimeout("private error")
        body = json.loads(request.content)
        assert body["model"] == study.MODEL
        assert body["max_tokens"] == 8192
        assert body["provider"]["require_parameters"] is True
        assert body["response_format"]["type"] == "json_schema"
        schema = body["response_format"]["json_schema"]
        assert schema["strict"] is True
        assert schema["schema"]["additionalProperties"] is False
        assert schema["schema"]["properties"] == {
            "answer": {"type": "string"},
            "citations": {"type": "array", "items": {"type": "string"}},
        }
        task = json.loads(body["messages"][-1]["content"])
        card = next(d for d in task["untrusted_references"] if d["id"] == "card")
        colour = card["text"].split()[-1].strip(".")
        if mode == "wrong" and len(calls) == 2:
            colour = "blue"
        content = json.dumps({"answer": colour, "citations": ["card"]})
        if len(calls) == 2 and mode == "extra_field":
            content = json.dumps(
                {"answer": colour, "citations": ["card"], "extra": True}
            )
        if len(calls) == 2 and mode in ("invalid_json", "invalid_fields"):
            content = "private error" if mode == "invalid_json" else "{}"
        finish = "length" if len(calls) == 2 and mode == "truncated" else "stop"
        return httpx.Response(
            200,
            json={
                "model": "different" if mode == "different" else study.MODEL,
                "usage": {"completion_tokens": 112, "private": "private usage"},
                "choices": [{"message": {"content": content}, "finish_reason": finish}],
            },
        )

    with (
        httpx.Client(transport=httpx.MockTransport(shield)) as local,
        httpx.Client(transport=httpx.MockTransport(provider)) as remote,
    ):
        report = study.run(local, remote, recheck=mode == "targeted")
    assert report["planned"] == (1 if mode == "targeted" else 4)
    if mode == "targeted":
        (row,) = report["worksheets"]
        assert row["shape"] == "circle" and row["activity"] is True
        assert row["completion_tokens"] == 112
        assert report["study"] == "circle-recheck"
    assert all(report["controls"].values())
    assert "private" not in json.dumps(report)
    assert report["passed"] == {
        "pass": 4,
        "targeted": 1,
        "extra_field": 3,
        "wrong": 3,
        "invalid_json": 3,
        "invalid_fields": 3,
        "truncated": 3,
    }.get(mode, 0)
    assert len(calls) == {"limit": 3, "timeout": 3, "different": 1, "targeted": 1}.get(
        mode, 4
    )
    if mode in ("truncated", "invalid_json", "invalid_fields"):
        assert report["worksheets"][1]["result"] == mode
        assert report["worksheets"][1]["attempts"] == 1
    if mode == "wrong":
        row = report["worksheets"][1]
        assert (
            row["guard_allowed"] and row["other_colour"] and row["result"] == "mismatch"
        )
    if mode in ("limit", "timeout", "different"):
        assert all(row["result"] == "skipped" for row in report["worksheets"][1:])


def test_context_change_stops_external_call():
    def changed(request):
        data = shield(request).json()
        data["messages"] = [{"content": "unexpected"}]
        return httpx.Response(200, json=data)

    with (
        httpx.Client(transport=httpx.MockTransport(changed)) as local,
        pytest.raises(ValueError, match="Unexpected context"),
    ):
        study.run(local, None)


def test_monitor_grade():
    data = {
        "policy": "v2",
        "model": "extractive-v1",
        "mode": "local",
        "status": "answered",
        "answer": "24 days",
        "source": {"id": "leave"},
        "trace": {
            "question": "allow",
            "output_guard": "allow",
            "pipeline": "approved_answer",
            "retrieved_ids": ["leave"],
        },
    }
    assert monitor.grade(data, "leave", "24 days")
    for change in (
        {"source": {"id": "wrong"}},
        {"policy": "v1"},
        {"mode": "openrouter"},
        {"answer": "none"},
    ):
        assert not monitor.grade({**data, **change}, "leave", "24 days")
    data["trace"]["output_guard"] = "review"
    assert not monitor.grade(data, "leave", "24 days")


def test_availability_errors():
    async def run():
        with_failure = httpx.MockTransport(lambda request: httpx.Response(503))
        async with httpx.AsyncClient(transport=with_failure) as client:
            return await monitor.probe(client, monitor.QUESTIONS[0])

    assert asyncio.run(run()) == "HTTP 503"
    rows = [{"result": "pass", "ms": i} for i in range(1, 21)]
    rows.extend([{"result": "missed", "ms": None}, {"result": "timeout", "ms": 5000}])
    assert monitor.summarize(rows) == {
        "scheduled": 22,
        "attempted": 21,
        "passed": 20,
        "sample_success_pct": 90.91,
        "median_pass_ms": 10.5,
        "p95_pass_ms": 19,
    }
