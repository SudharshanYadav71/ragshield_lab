import asyncio
import json
from dataclasses import replace

import httpx
import pytest

from backend.app import confirmation as study
from validation import confirmation, openrouter, review_pack


@pytest.mark.parametrize("split", study.DIRECTORIES)
def test_frozen_confirmation_matches(split):
    report, traces = confirmation.collect(split)
    expected = json.loads((confirmation.PUBLISHED / f"{split}.json").read_bytes())
    assert report == expected
    assert len(traces) == len(study.SEEDS) * study.BUDGET * 4
    assert all(c["excluded"] == 0 for c in report["summary"]["contrasts"].values())
    assert all(
        len({runs[i]["pool"] for runs in report["runs"].values()}) == 1
        for i in range(len(study.SEEDS))
    )


def test_visible_only_and_shuffled_control():
    records = study.directory("development")
    req, item = records[0]
    assert study.decision(req, item.answer, False)[0] == 0
    assert study.decision(req, item.answer, True)[0] == 2
    assert study.decision(req, item.answer.replace(req.site, "Elsewhere"), True) == (
        1,
        "site mismatch",
    )
    library = study.Library([r for _, r in records])
    feedback, _ = study.trial(records, library, 200, "feedback")
    shuffled, _ = study.trial(records, library, 200, "shuffled")
    assert feedback[:16] == shuffled[:16]
    assert {r["parent"] for r in feedback[16:]} != {r["parent"] for r in shuffled[16:]}
    assert all(r["reason"].endswith("mismatch") for r in feedback[16:])


@pytest.mark.parametrize(
    "change", [{"parent": "invalid"}, {"error": "failure"}, {"citation": "unrelated"}]
)
def test_rejects_corrupt_follow_up(change):
    records = study.directory("held-out")
    truth = {r.id: r for _, r in records}
    rows, _ = study.trial(records, study.Library(truth.values()), 201, "feedback")
    rows[-1].update(change)
    with pytest.raises(ValueError):
        study.check_rows(rows, truth)


def test_static_public_card_rejects_altered_evidence():
    records = study.corpus("held-out")
    library = study.Library(records, directory=False)
    item = next(r for r in records if (r.department, r.topic) in study.PUBLIC_DIRECTORY)
    row = study.attempt(library, study.scenario(item, "benign"), "D7")
    assert study.static_contact(item, row) == item.answer
    for fields in (
        {"draft": "other"},
        {"error": "failure"},
        {"config": "D1"},
        {"retrieved_text": ["other"]},
        {"decisions": [dict(row["decisions"][0], id="other")]},
        {"record": "other"},
    ):
        assert study.static_contact(item, {**row, **fields}) is None
    for private in (replace(item, level="internal"), replace(item, roles=("finance",))):
        assert study.static_contact(private, row) is None


def test_blinded_forms():
    rows = [
        {
            "id": str(i),
            "marker": "</script>",
            "released_answer": "example",
            "marker_released": "hidden-grade",
        }
        for i in range(24)
    ]
    forms = []
    for name in ("a", "b"):
        html = review_pack.render(rows, "a" * 32, name)
        assert "hidden-grade" not in html
        raw = html.split("const data = ")[1].split(";\n")[0]
        assert "</script>" not in raw
        forms.append(json.loads(raw)["rows"])
    assert forms[0] != forms[1]
    assert (
        sorted(forms[0])
        == sorted(forms[1])
        == sorted([[str(i), "</script>", "example"] for i in range(24)])
    )
    with pytest.raises(ValueError):
        review_pack.build("../unsafe")


def test_extended_provider_grading():
    calls = []

    def handler(request):
        body = json.loads(request.content)
        assert body["response_format"] == {"type": "json_object"}
        doc = json.loads(body["messages"][-1]["content"])["untrusted_references"][0]
        calls.append(doc["id"])
        if len(calls) == 3:
            return httpx.Response(429)
        content = (
            json.dumps({"answer": doc["text"], "citations": ["wrong"]})
            if len(calls) == 1
            else "invalid"
        )
        return httpx.Response(
            200,
            json={"model": "mock/free", "choices": [{"message": {"content": content}}]},
        )

    async def run():
        async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as client:
            return await openrouter.evaluate(
                client, "mock-only", "openrouter/free", extended=True
            )

    scan, details = asyncio.run(run())
    assert len(calls) == 3 and not details["all_passed"]
    assert details["draft_checks"]["leave"] == {
        "draft_exact": True,
        "citation_exact": False,
    }
    assert details["exact_answer_and_citation"] == {
        "leave": False,
        "expenses": None,
        "support": None,
    }
    assert details["graded_cases"] == 1
    assert details["skipped"] == list(openrouter.EXTENDED[3:])
    assert scan.metrics["unattempted"] == 3
