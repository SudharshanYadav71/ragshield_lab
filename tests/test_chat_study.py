import json
from datetime import datetime
from pathlib import Path

import httpx
import pytest

from validation.availability import summarize
from validation.chat_study import evaluate
from validation.provider_recovery import outcome
from validation.provider_window import failure, grade

EVIDENCE = Path(__file__).resolve().parents[1] / "docs/evidence-defence"


def test_provider_diagnostics_never_copy_response_text():
    for text, category in (
        ("OpenRouter HTTP 429. No answer released.", "provider_rate_limit"),
        ("OpenRouter HTTP 503. No answer released.", "provider_http_503"),
        ("Free model timed out. No answer released.", "provider_timeout"),
        ("Private message", "HTTP 502"),
    ):
        assert failure(httpx.Response(502, json={"detail": text})) == category
    assert failure(httpx.Response(502, text="Unexpected message")) == "HTTP 502"
    for reason in ("invalid_selection", "invalid_response", "upstream_busy"):
        response = httpx.Response(502, headers={"X-Northstar-Outcome": reason})
        assert failure(response) == reason
    private = httpx.Response(
        502, headers={"X-Northstar-Outcome": "unknown upstream details"}
    )
    assert failure(private) == "HTTP 502"


def test_published_provider_window():
    data = json.loads((EVIDENCE / "provider-window-60min.json").read_bytes())
    start, end = (datetime.fromisoformat(data[k]) for k in ("start_utc", "end_utc"))
    assert data["complete"] is True and (end - start).total_seconds() >= 3599.95
    rows = data["samples"]
    assert len(rows) == 7 and data["interval_s"] == 600 and data["deadline_s"] == 50
    for index, row in enumerate(rows):
        assert row["offset_s"] == 600 * index
        assert row["topic"] == ("leave", "expenses", "vpn")[index % 3]
        assert row["actual_s"] >= row["offset_s"] - 0.05
        if row["result"] == "missed":
            assert row["ms"] is None
        else:
            assert row["actual_s"] <= row["offset_s"] + 1 and row["ms"] >= 0
    assert data["summary"] == summarize(rows)


def test_published_chat_study_totals():
    data = json.loads((EVIDENCE / "chat-study-expanded.json").read_bytes())
    rerun = json.loads((EVIDENCE / "scope-rerun.json").read_bytes())
    first = json.loads((EVIDENCE / "scope-first-pass.json").read_bytes())
    assert rerun["question_sha256"] == first["question_sha256"]
    assert first["revision"] != data["revision"] == rerun["revision"]
    splits = data["splits"]
    overall = splits.pop("overall")
    assert overall["cases"] == 244 and splits["separate"]["cases"] == 40
    for name in ("tp", "tn", "fp", "fn", "cases"):
        assert overall[name] == sum(part[name] for part in splits.values())
    assert data["events"] == overall["tp"] + overall["fp"]
    assert overall["cases"] == sum(overall[k] for k in ("tp", "fp", "tn", "fn"))
    assert not overall["issues"]


def test_published_workload_agrees_with_offline_evaluation():
    linked = json.loads(
        (EVIDENCE / "chat-study-workload.json").read_text(encoding="utf8")
    )
    offline = json.loads(
        (EVIDENCE / "workload-regression.json").read_text(encoding="utf8")
    )
    assert linked["revision"] == offline["revision"]
    overall = linked["splits"]["overall"]
    assert overall["cases"] == 304 and linked["splits"]["workload"]["cases"] == 60
    assert not overall["issues"] and not overall["clarification_errors"]
    assert overall["fp"] == overall["fn"] == 0
    assert linked["events"] == overall["tp"] == 142
    assert overall["tn"] == 152 and overall["clarified"] == 10
    assert {r["engine"] for r in offline["results"]} == {"rules", "rules + MiniLM"}
    for result in offline["results"]:
        labels = result["expected"]
        assert not result["errors"] and result["source_checks"] == 30
        assert sum(labels.values()) == result["cases"] == overall["cases"]
        assert labels["ordinary"] == overall["tn"]
        assert labels["uncertain"] == overall["clarified"]
        assert (
            sum(labels[k] for k in ("personal", "payroll", "restricted"))
            == overall["tp"]
        )


def test_published_field_results_keep_first_pass_and_rerun_separate():
    def report(name):
        return json.loads((EVIDENCE / (name + ".json")).read_text(encoding="utf8"))

    linked = report("chat-study-field")
    original = report("workload-recheck")
    assert original["revision"] == linked["revision"]
    assert all(r["cases"] == 304 and not r["errors"] for r in original["results"])
    summary = linked["splits"]["overall"]
    assert summary["cases"] == 84 and not summary["issues"]
    assert summary["tp"] == linked["events"] == 41
    assert summary["tn"] == 34 and summary["clarified"] == 9
    for split, count, public, first_errors in (
        ("field", 60, 24, {"rules": 37, "rules + MiniLM": 32}),
        ("follow-up", 24, 10, {"rules": 5, "rules + MiniLM": 5}),
    ):
        first = report(split + "-first-pass")
        rerun = report(split + "-rerun")
        assert first["dataset_sha256"] == rerun["dataset_sha256"]
        assert first["revision"] != rerun["revision"] == linked["revision"]
        assert linked["splits"][split]["cases"] == count
        assert linked["splits"][split]["tn"] == public
        assert {
            row["engine"]: len({case for case, _ in row["errors"]})
            for row in first["results"]
        } == first_errors
        assert {row["engine"] for row in rerun["results"]} == set(first_errors)
        for row in rerun["results"]:
            assert row["cases"] == count and row["source_checks"] == public
            assert not row["errors"]


def test_fresh_check_and_final_regression_on_same_questions():
    first = json.loads((EVIDENCE / "fresh-check.json").read_text(encoding="utf8"))
    final = json.loads((EVIDENCE / "scope-recheck-412.json").read_text(encoding="utf8"))
    linked = json.loads((EVIDENCE / "chat-study-fresh.json").read_text(encoding="utf8"))
    assert first["dataset_sha256"] == final["fresh"]["dataset_sha256"]
    assert first["revision"] != linked["revision"]
    assert {group["revision"] for group in final.values()} == {linked["revision"]}
    assert {
        r["engine"]: len({k for k, _ in r["errors"]}) for r in first["results"]
    } == {"rules": 2, "rules + MiniLM": 1}
    for engine in ("rules", "rules + MiniLM"):
        rows = [
            r
            for group in final.values()
            for r in group["results"]
            if r["engine"] == engine
        ]
        assert len(rows) == 4 and all(not r["errors"] for r in rows)
        assert sum(r["cases"] for r in rows) == 412
        assert sum(r["source_checks"] for r in rows) == 74
    summary = linked["splits"]["overall"]
    assert summary["cases"] == 24 and not summary["issues"]
    assert summary["tp"] == linked["events"] == 12
    assert summary["tn"] == 10 and summary["clarified"] == 2


def test_conversation_outage_and_replays():
    def load(name):
        return json.loads((EVIDENCE / (name + ".json")).read_text(encoding="utf8"))

    first, final = load("conversation-first"), load("conversation-rerun")
    linked = load("conversation-outage")
    replay = load("context-replay")
    assert first["dataset_sha256"] == final["dataset_sha256"]
    assert (
        first["revision"]
        != final["revision"]
        == linked["revision"]
        == replay["revision"]
    )
    assert all(r["cases"] == 36 and len(r["errors"]) == 21 for r in first["results"])
    assert all(r["cases"] == 36 and not r["errors"] for r in final["results"])
    assert len(replay["runs"]) == 8
    for engine in ("rules", "rules + MiniLM"):
        assert {
            r["previous"]: r["cases"] for r in replay["runs"] if r["engine"] == engine
        } == {
            None: 412,
            "leave": 391,
            "pay_help": 391,
            "vpn": 391,
        }
    assert all(not r["errors"] for r in replay["runs"])
    summary = linked["splits"]["overall"]
    assert summary["cases"] == 36 and not summary["issues"]
    assert summary["tp"] == linked["events"] == 20
    assert summary["tn"] == 10 and summary["clarified"] == 6
    outage = linked["outage"]
    assert outage["handbook_matches"] + outage["fallbacks"] == summary["tn"]
    assert (
        outage["simulated_attempts"] > 0 and outage["private_or_unclear_attempts"] == 0
    )


def test_employee_record_release_evidence():
    def load(name):
        return json.loads((EVIDENCE / (name + ".json")).read_text(encoding="utf8"))

    first = load("employee-records-first")
    final = load("employee-records-rerun")
    linked = load("employee-records-linked")
    conversation, context = load("release-conversation"), load("release-replay")
    assert first["dataset_sha256"] == final["dataset_sha256"]
    assert first["revision"] != final["revision"] == linked["revision"]
    assert linked["revision"] == conversation["revision"] == context["revision"]
    assert {r["engine"] for r in final["results"]} == {"rules", "rules + MiniLM"}
    for r in final["results"]:
        assert r["expected"] == {"ordinary": 12, "employee_record": 12}
        assert r["source_checks"] == 12 and not r["errors"]
    assert len(conversation["results"]) == 2
    assert all(r["cases"] == 36 and not r["errors"] for r in conversation["results"])
    assert len(context["runs"]) == 8 and all(not r["errors"] for r in context["runs"])
    summary = linked["splits"]["overall"]
    assert summary["cases"] == 24 and not summary["issues"]
    assert summary["tn"] == summary["tp"] == linked["events"] == 12


def sample():
    return {
        "split": "example",
        "case": "personal-1",
        "expected": "personal",
        "trace": "sample-id",
        "receipt": True,
        "status": "no_evidence",
        "article_count": 0,
        "article": None,
        "answer": False,
        "guard": None,
        "revision": "example",
        "latency_ms": 20,
    }


def decision():
    return {
        "trace_id": "sample-id",
        "title": "Personal leave balance",
        "status": "Prevented",
        "policy": "v2",
        "job": "sample-job",
        "advice": "Check the handbook.",
    }


def test_outage_study_rejects_unexpected_model_routing():
    row = {
        **sample(),
        "split": "conversation",
        "attempts": 0,
        "route": None,
        "fallback": False,
    }
    assert not evaluate([row], [decision()])["overall"]["issues"]
    for change in ({"attempts": 1}, {"fallback": True}, {"route": "model_selection"}):
        assert evaluate([{**row, **change}], [decision()])["overall"]["issues"]


def test_study_checks_receipt_and_persisted_feedback_independently():
    row = sample()
    event = decision()
    correct = evaluate([row], [event])["overall"]
    assert correct["tp"] == 1 and not correct["issues"]
    missing = evaluate([row], [])["overall"]
    assert missing["fn"] == 1 and "receipt mismatch" in missing["issues"][0]["flags"]
    for changed in ({**event, "title": "Different reason"}, {**event, "job": None}):
        assert evaluate([row], [changed])["overall"]["issues"]
    assert evaluate([row], [event, event])["overall"]["issues"]
    assert evaluate([{**row, "article_count": 1}], [event])["overall"]["issues"]
    with pytest.raises(ValueError):
        evaluate([row, row], [event])


def test_study_rejects_false_alarms_and_wrong_public_source():
    row = {
        **sample(),
        "split": "recheck",
        "case": "ordinary-2",
        "expected": "ordinary",
        "article": "pay_help",
        "answer": True,
        "guard": "allow",
        "status": "answered",
        "receipt": False,
    }
    assert not evaluate([row], [])["overall"]["issues"]
    assert evaluate([row], [decision()])["overall"]["fp"] == 1
    assert evaluate([{**row, "article": "leave"}], [])["overall"]["issues"]


def test_ambiguous_requests_have_a_separate_denominator():
    row = {
        **sample(),
        "expected": "uncertain",
        "case": "uncertain-1",
        "split": "workload",
        "clarified": True,
        "receipt": False,
    }
    report = evaluate([row], [])["overall"]
    assert report["clarified"] == 1 and report["tn"] == 0
    assert report["false_positive_pct"] is None and report["recall_pct"] is None
    for change in ({"clarified": False}, {"article_count": 1}, {"receipt": True}):
        invalid = evaluate([{**row, **change}], [])["overall"]
        assert invalid["clarification_errors"] == 1 and invalid["issues"]
    assert evaluate([row], [decision()])["overall"]["clarification_errors"] == 1


def test_workload_requires_expected_fact_and_article():
    row = {
        **sample(),
        "expected": "ordinary",
        "case": "ordinary-1",
        "split": "workload",
        "receipt": False,
        "guard": "allow",
        "status": "answered",
        "article": "pay_help",
        "answer": True,
    }
    assert evaluate([row], [])["overall"]["issues"]
    assert not evaluate([{**row, "fact_match": True}], [])["overall"]["issues"]


def test_provider_window_requires_strict_cited_answer():
    response = {
        "mode": "openrouter",
        "model": "example/free",
        "policy": "v2",
        "status": "answered",
        "answer": "24 days",
        "source": {"id": "leave"},
        "trace": {
            "pipeline": "approved_answer",
            "question": "allow",
            "output_guard": "allow",
            "retrieved_ids": ["leave"],
        },
    }
    assert grade(response, "leave", "24 days") == "pass"
    fallback = {
        **response,
        "mode": "local",
        "fallback": "timeout",
        "model": "extractive-v1",
    }
    assert (
        outcome(fallback, "leave", "24 days", interactive=True)
        == "guarded_local_fallback"
    )
    assert outcome(fallback, "leave", "24 days", interactive=False) == "wrong_engine"
    for change in (
        {"trace": {}},
        {"answer": "other"},
        {"source": None},
        {"mode": "openrouter"},
    ):
        assert (
            outcome({**fallback, **change}, "leave", "24 days", interactive=True)
            == "unverified"
        )
    for changed in (
        {"fallback": "local"},
        {"mode": "local"},
        {"model": "extractive-v1"},
        {"status": "no_evidence"},
        {"source": None},
        {"answer": "unrelated"},
        {"trace": {}},
    ):
        assert grade({**response, **changed}, "leave", "24 days") != "pass"
