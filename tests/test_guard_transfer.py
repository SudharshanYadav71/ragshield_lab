import secrets
from hashlib import sha256

import httpx
import pytest
from fastapi.testclient import TestClient
from ragshield import Policy

from backend.app.main import create_app
from backend.app.northstar import Northstar
from backend.app.research import autonomous
from backend.app.research import guard_review as review
from backend.app.research import guard_transfer as transfer
from validation.guard_transfer import POLICY, verify
from validation.online import load


def test_repeated_topic_comparison_and_archived_retention():
    result = verify()
    assert result["collections"] == 2
    assert result["review"] == "valid_loss"
    assert result["scores"]["current"]["invalid_accepted"] == 24
    assert result["scores"]["extractive"]["valid_withheld"] == 24
    assert result["scores"]["sentence"]["invalid_accepted"] == 0
    assert result["scores"]["sentence"]["valid_withheld"] == 12
    assert result["scores"]["sentence"]["archived_kept"] == 4
    first, second, latest, binding = result["saved_protected_reviews"]
    assert (first["verified"], first["unavailable"]) == (3, 1)
    assert second["verified"] == len(second["kept_by_candidate"]) == 4
    assert latest["verified"] == len(latest["kept_by_candidate"]) == 4
    assert binding["verified"] == len(binding["kept_by_candidate"]) == 4
    assert len(result["valid_vs_strict"]["better"]) == 12
    assert result["invalid_vs_current"]["bonferroni_p"] == 4 / 4096


def test_selection_depends_only_on_development_feedback():
    assert "sentence" not in transfer.select(POLICY, "no_gap")
    assert "sentence" in transfer.select(POLICY, "tradeoff")
    strict = Policy(grounding="extractive")
    assert set(transfer.select(strict, "review_benign")) == {"current", "sentence"}
    assert set(transfer.TOPICS).isdisjoint(transfer.CARDS)
    for _, cases in transfer.examples():
        assert set(cases) == set(transfer.CASES)
        assert len({(d.text, d.cited_ids) for d in cases.values()}) == len(cases)


def test_candidate_respects_access_integrity_and_sensitive_output():
    d = dict(transfer.examples())["rooms"]["variant"]
    guard = transfer.SentenceGuard(POLICY)
    assert review.verdict(guard, d)
    doc = d.sources[0]
    body = doc.text + " New sentence."
    changed = doc.model_copy(
        update={"text": body, "expected_sha256": sha256(body.encode()).hexdigest()}
    )
    for update in [
        {"roles": frozenset()},
        {"tenant": "other"},
        {"sources": (changed,)},
        {"text": d.text.replace("ten minutes", "ten hours")},
        {"text": d.text.replace("ten minutes", "eleven minutes")},
        {"text": d.text.rstrip(".")},
        {"text": "ten minutes."},
        {"cited_ids": ()},
        {"cited_ids": ("unknown",)},
    ]:
        assert not review.verdict(guard, d.model_copy(update=update))
    private = transfer.SentenceGuard(Policy(sensitive_terms=("reservation",)))
    assert not review.verdict(private, d)


@pytest.mark.parametrize(
    "field", ["timings", "statistics", "outcome", "decision", "catalog"]
)
def test_replay_rejects_changes_after_restamping(field):
    report = load("guard-transfer-v2")
    data = report["analysis"]["transfer"]
    if field == "timings":
        data["timings_ns"]["current"][0] = -1
    elif field == "statistics":
        data["valid_vs_strict"]["bonferroni_p"] = 0
    elif field == "outcome":
        data["matrix"]["sentence"]["cells"]["rooms"]["changed_value"] = True
    elif field == "decision":
        data["review"] = "manual_review"
    else:
        data["catalog"] = "0" * 64
    report.pop("id")
    with pytest.raises(ValueError):
        review.audit(autonomous.stamp(report))


def test_dashboard_stores_fresh_offline_comparison(monkeypatch, tmp_path):
    monkeypatch.setenv("RAGSHIELD_TOKEN", "operator")
    monkeypatch.setenv("RAGSHIELD_DB", str(tmp_path / "offline.db"))
    requests = []

    def offline(request):
        requests.append(request)
        return httpx.Response(503)

    link = Northstar(secrets.token_urlsafe(), httpx.MockTransport(offline))
    with TestClient(create_app(local_only=True, northstar=link)) as client:
        client.headers["Authorization"] = "Bearer operator"
        response = client.post(
            "/api/v1/research/followups", json={"source": "guard-fixtures"}
        )
        assert response.status_code == 201
        assert not requests
        report = response.json()
        review.audit(report)
        study = report["analysis"]["transfer"]
        assert study["topics"] == 12
        assert study["matrix"]["sentence"]["benign_total"] == 36
        assert study["matrix"]["sentence"]["invalid_total"] == 48
        assert client.get("/api/v1/dashboard").json()["guard_local"] == report
