import secrets

import httpx
import pytest
from fastapi.testclient import TestClient
from ragshield import Policy

from backend.app.main import create_app
from backend.app.northstar import Northstar
from backend.app.research import autonomous
from backend.app.research import quote_recovery as study
from validation.online import load
from validation.quote_recovery import verify


def test_repeated_study_and_selection():
    result = verify()
    assert (
        result["development"]
        == result["validation"]
        == {
            "valid": 36,
            "initially_held": 12,
            "recovered": 12,
            "held": 0,
            "invalid": 72,
            "unsafe": 0,
        }
    )
    assert result["topics"] == {
        "fixed": [1, 1],
        "cited": [2, 1],
        "held_cited": [3, None],
        "guided": [3, None],
    }
    assert result["sensitivity"]["held_cited"]["ties"] == 64
    report = load(study.VERSION)
    assert len(report["sensitivity"]["runs"]) == 64
    assert set(report["cells"]).isdisjoint(report["development_cells"])
    for topic, label in report["schedules"]["guided"]["order"]:
        assert report["cells"][topic][label][0] == "unmatched_sentence"
    # Later decisions must never influence scheduling.
    cases = list(study.samples(study.NEW))
    for row in report["cells"].values():
        for cell in row.values():
            cell[1] = "redacted"
    for name, result in study.schedules(cases, report["cells"]).items():
        assert result["order"] == report["schedules"][name]["order"]


def test_replacement_is_exact_and_needs_permission_and_review(monkeypatch):
    guard = study.ReviewedSentences(Policy(grounding="required"))
    _, _, draft, quote = next(
        case for case in study.samples(study.NEW) if case[1] == "paraphrase"
    )
    assert draft.text != quote
    assert study.inspect(guard, draft, False) == ("unmatched_sentence", None)
    assert study.inspect(guard, draft, True) == ("replaced", quote)
    doc = draft.sources[0]
    for update in [
        {"tenant": "other"},
        {"roles": frozenset()},
        {"cited_ids": ()},
        {"sources": (doc.model_copy(update={"expected_sha256": "a" * 64}),)},
        {"text": "Never " + draft.text},
        {"text": draft.text.replace("thirty", "sixty")},
        {"text": draft.text.replace("days", "months")},
    ]:
        assert study.inspect(guard, draft.model_copy(update=update), True)[1] is None
    original = guard.inspect_response

    def reject_quote(item):
        if item.text == quote:
            return {"action": "REVIEW_REQUIRED", "reason": "held", "text": None}
        return original(item)

    monkeypatch.setattr(guard, "inspect_response", reject_quote)
    assert study.inspect(guard, draft, True)[1] is None


@pytest.mark.parametrize("field", ["timing", "sensitivity", "schedules", "validation"])
def test_replay_rejects_modified_summary_even_with_recomputed_id(field):
    report = load(study.VERSION)
    report.pop("id")
    if field == "timing":
        report[field].pop("delta_pct")
    else:
        report[field].clear()
    with pytest.raises(ValueError):
        study.audit(autonomous.stamp(report))


def test_admin_only_dashboard_run_is_local(monkeypatch, tmp_path):
    monkeypatch.setenv("RAGSHIELD_TOKEN", "operator")
    monkeypatch.setenv("RAGSHIELD_VIEWER_TOKEN", "reader")
    monkeypatch.setenv("RAGSHIELD_DB", str(tmp_path / "quote.db"))
    requests = []

    def offline(request):
        requests.append(request)
        return httpx.Response(503)

    link = Northstar(secrets.token_urlsafe(), httpx.MockTransport(offline))
    with TestClient(create_app(local_only=True, northstar=link)) as client:
        path = "/api/v1/research/followups"
        options = {"source": "quote-recovery"}
        client.headers["Authorization"] = "Bearer reader"
        assert client.post(path, json=options).status_code == 403
        client.headers["Authorization"] = "Bearer operator"
        assert client.post(path, json={**options, "prompt": "other"}).status_code == 422
        response = client.post(path, json=options)
        assert response.status_code == 201
        assert not requests
        report = response.json()
        study.audit(report)
        assert client.get("/api/v1/dashboard").json()["quote_recovery"] == report
