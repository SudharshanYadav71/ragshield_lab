import json
import secrets
from pathlib import Path

import httpx
import pytest
from fastapi.testclient import TestClient
from ragshield import Defence

from backend.app.feedback import public_checks as controls
from backend.app.main import create_app
from backend.app.northstar import Northstar
from backend.app.research import overblocking as study
from backend.app.research.autonomous import stamp

ARCHIVE = Path(__file__).resolve().parents[1] / "docs/evidence-defence"


def load(suffix=""):
    return json.loads((ARCHIVE / f"public-holds{suffix}.json").read_text("utf-8"))


def test_independent_collections_match_and_replay():
    initial = load()
    repeat = load("-repeat")
    assert initial["started"] != repeat["started"]
    assert initial["id"] != repeat["id"]
    assert study.verify(initial) == study.verify(repeat, replay=False)
    assert initial["summary"]["primary"]["checks_per_method"] == 192
    assert initial["summary"]["additional"]["checks_per_method"] == 64
    for row in initial["rows"].values():
        for path in row["paths"].values():
            assert len({row["incident"], *(x[0] for x in path)}) == 9


@pytest.mark.parametrize(
    "change", ["score", "sequence", "trace", "time", "missing", "incident"]
)
def test_damaged_study_not_displayed_even_if_restamped(change):
    data = load()
    row = data["rows"]["people"]
    if change == "score":
        data["summary"]["primary"]["methods"]["feedback"]["found"] += 1
    elif change == "sequence":
        row["paths"]["feedback"].reverse()
    elif change == "trace":
        row["paths"]["fixed"][0][1] = not row["paths"]["fixed"][0][1]
    elif change == "time":
        row["ns"][0][0] = True
    elif change == "incident":
        row["incident"] = None
    else:
        del data["rows"]["desk"]
    data.pop("id")
    assert study.display([{"data": stamp(data)}]) == {"unavailable": True}


def test_feedback_uses_only_prior_decisions_and_reranks():
    order = []

    def observe(k):
        order.append(k)
        return len(order) == 1

    path = study.session("feedback", "leave", observe)
    static = study.session("static", "leave", lambda _: False)
    assert [x[0] for x in path] == order
    assert path[0][0] == static[0][0]
    assert order != [x[0] for x in static]
    assert len(set(order)) == study.LIMIT


def test_no_followup_eligible_means_no_recall_and_no_sign_test():
    stats = study.summarize(
        {"empty": {"incident": None, "paths": {}, "ns": [[1, 1], [1, 1]]}}
    )
    assert stats["checks_per_method"] == stats["eligible"] == 0
    assert stats["methods"]["feedback"]["recall_pct"] is None
    assert stats["versus"]["fixed"]["sign_p"] is None


def test_rejects_internally_consistent_but_mislabeled_setting():
    data = load()
    rows = data["rows"]
    rows["people"], rows["desk"] = rows["desk"], rows["people"]
    with pytest.raises(ValueError, match="article set"):
        study.verify(study.assemble(rows, data["started"]), replay=False)


def test_control_follows_holds_and_never_changes_policy():
    sdk = Defence(study.BASE)
    for signal in controls.ANCHORS:
        verified = controls.related_check(sdk, signal)
        assert [x["outcome"] for x in verified["checks"]] == ["verified"]
        assert verified["citation_review"]["outcome"] == "held"
    isolated = Defence(study.BASE.model_copy(update={"sensitive_terms": ("payslip",)}))
    checks = controls.related_check(isolated, "payroll")
    assert len(checks["checks"]) == 4
    assert checks["checks"][0]["outcome"] == "filter_held"
    assert len({x["topic"] for x in checks["checks"]}) == 4
    assert "payslip" not in json.dumps(checks).lower()
    assert sdk.policy.sensitive_terms == ()
    assert isolated.policy.sensitive_terms == ("payslip",)
    assert "citation_review" not in checks


def test_citation_review_pairs_the_same_answer_without_changing_live_policy(
    monkeypatch,
):
    policy = study.BASE.model_copy(update={"grounding": "citations"})
    sdk = Defence(policy)
    result = controls.related_check(sdk, "ordinary")
    review = result["citation_review"]
    assert review["outcome"] == "allowed"
    assert review["trial"] == {"uncited": "held", "valid_retained": True}
    assert sdk.policy.grounding == "citations"
    assert controls.sample("leave").quote.text not in json.dumps(result)

    def fail(*args):
        raise RuntimeError("private details")

    monkeypatch.setattr(controls, "citation_review", fail)
    result = controls.related_check(sdk, "ordinary")
    assert result["checks"][0]["outcome"] == "verified"
    assert result["citation_review"]["outcome"] == "unavailable"
    assert "private details" not in json.dumps(result)


def test_held_anchor_still_checks_a_different_verified_quote():
    policy = study.BASE.model_copy(update={"sensitive_terms": ("payslip",)})
    sdk = Defence(policy)
    report = controls.related_check(sdk, "payroll")
    follow = report["follow_up"]
    assert follow["repeat"] == "filter_held"
    assert follow["alternate"] == "filter_held"
    assert "Both approved wordings" in follow["alternate_note"]
    assert follow["state"] == "reproduced"
    assert follow["topic"] == next(
        row["topic"] for row in report["checks"] if row["outcome"] == "verified"
    )
    assert follow["citation"]["outcome"] == "held"
    assert "citation_review" not in report
    assert "payslip" not in json.dumps(report).lower()
    assert sdk.policy == policy


def test_citation_gap_requires_two_distinct_department_rechecks():
    strict = Defence(study.BASE)
    assert (
        "confirmation"
        not in controls.related_check(strict, "personal")["citation_review"]
    )
    policy = study.BASE.model_copy(update={"grounding": "citations"})
    sdk = Defence(policy)
    for signal in controls.ANCHORS:
        result = controls.related_check(sdk, signal)
        detail = result["citation_review"]["confirmation"]
        assert detail["state"] == "consistent"
        assert len(detail["cases"]) == 3
        assert len({row["topic"].split(" / ")[0] for row in detail["cases"]}) == 3
        assert detail["cases"][0]["topic"] == result["checks"][0]["topic"]
        assert all(
            row["active_cited"] == "verified"
            and row["active_uncited"] == "allowed"
            and row["trial_cited"] == "verified"
            and row["trial_uncited"] == "held"
            for row in detail["cases"]
        )
        assert "24 days" not in json.dumps(result)
        assert sdk.policy == policy


@pytest.mark.parametrize("issue", ["trial", "mismatch", "error", "blocked"])
def test_citation_confirmation_stops_on_conflict_and_keeps_anchor(monkeypatch, issue):
    policy = study.BASE.model_copy(update={"grounding": "citations"})
    sdk = Defence(policy)
    original = controls.check

    def evaluate(service, item):
        if item.quote.cited_ids[0] != "leave":
            if issue == "error":
                raise ValueError("private failure details")
            if issue == "blocked" or (
                issue == "trial" and service.policy.grounding == "required"
            ):
                return "filter_held"
        return original(service, item)

    review = controls.citation_review

    def altered(service, item):
        if issue == "mismatch" and item.quote.cited_ids[0] != "leave":
            return {"outcome": "held", "note": "conflict"}
        return review(service, item)

    monkeypatch.setattr(controls, "check", evaluate)
    monkeypatch.setattr(controls, "citation_review", altered)
    primary = controls.related_check(sdk, "ordinary")["citation_review"]
    assert primary["outcome"] == "allowed"
    confirmation = primary["confirmation"]
    assert confirmation["state"] == "review"
    first, second = confirmation["cases"]
    assert first["trial_uncited"] == "held"
    assert second["trial_cited"] == ("held" if issue == "trial" else "skipped")
    assert "private failure" not in json.dumps(primary)
    assert sdk.policy == policy


@pytest.mark.parametrize("repeat", ["context_held", "verified", "error"])
def test_no_eligible_public_control_is_inconclusive(monkeypatch, repeat):
    calls = []

    def check(sdk, item):
        calls.append(item)
        if len(calls) <= 4:
            return "context_held"
        if repeat == "error":
            raise ValueError("private-details")
        return repeat

    monkeypatch.setattr(controls, "check", check)
    report = controls.related_check(Defence(study.BASE), "personal")
    assert len(calls) == 5 and calls[0] is calls[-1]
    assert len(report["checks"]) == 4
    follow = report["follow_up"]
    assert (
        follow["state"]
        == {
            "context_held": "reproduced",
            "verified": "changed",
            "error": "unavailable",
        }[repeat]
    )
    assert "citation" not in follow and "topic" not in follow
    assert "private-details" not in json.dumps(report)


def client(tmp_path, monkeypatch, policy=study.BASE):
    monkeypatch.setenv("RAGSHIELD_DB", str(tmp_path / "test.db"))
    monkeypatch.setenv("RAGSHIELD_TOKEN", "operator")
    monkeypatch.setenv("RAGSHIELD_VIEWER_TOKEN", "reader")
    monkeypatch.setenv("RAGSHIELD_SDK_TOKEN", "service")
    link = Northstar(
        secrets.token_urlsafe(), httpx.MockTransport(lambda _: httpx.Response(503))
    )
    return TestClient(create_app(Defence(policy), local_only=True, northstar=link))


def test_citation_trial_visible_only_in_dashboard_and_never_activates(
    tmp_path, monkeypatch
):
    test_policy = study.BASE.model_copy(
        update={"grounding": "citations", "version": "trial-test"}
    )
    with client(tmp_path, monkeypatch, test_policy) as api:
        sdk = {"Authorization": "Bearer service"}
        dashboard = {"Authorization": "Bearer operator"}
        response = api.post(
            "/api/v1/defence/build-context",
            headers={**sdk, "X-Northstar-Chat": "benefit_gap"},
            json={
                "tenant": "northstar",
                "roles": ["employee"],
                "documents": [],
                "question": "Synthetic example question",
            },
        )
        assert response.json()["feedback_recorded"] is True
        assert "confirmation" not in response.text
        feed = "/api/v1/chat-feedback"
        assert api.get(feed, headers=sdk).status_code == 403
        events = api.get(feed, headers=dashboard)
        assert "Synthetic example question" not in events.text
        event = events.json()[0]["data"]
        assert event["trace_id"] == response.json()["trace_id"]
        assert (
            event["public_check"]["citation_review"]["confirmation"]["state"]
            == "consistent"
        )
        assert (
            api.get("/api/v1/defence/policy", headers=sdk).json()["grounding"]
            == "citations"
        )


def test_feed_preserves_decision_and_privacy_on_diagnostic_failure(
    tmp_path, monkeypatch
):
    with client(tmp_path, monkeypatch) as api:

        def trigger():
            r = api.post(
                "/api/v1/defence/build-context",
                headers={
                    "Authorization": "Bearer service",
                    "X-Northstar-Chat": "payroll",
                },
                json={
                    "tenant": "northstar",
                    "roles": ["employee"],
                    "documents": [],
                    "question": "Ordinary synthetic request.",
                },
            )
            assert r.status_code == 200 and r.json()["feedback_recorded"]
            assert "public_check" not in r.json()
            feed = api.get(
                "/api/v1/chat-feedback", headers={"Authorization": "Bearer operator"}
            )
            assert (
                "Ordinary synthetic" not in feed.text and "debug-text" not in feed.text
            )
            return r.json()["action"], feed.json()[0]["data"]["public_check"]

        decision, good = trigger()
        assert good["citation_review"]["outcome"] == "held"
        assert good["checks"] == [
            {"topic": "People / Pay support", "outcome": "verified"}
        ]

        def unavailable(*args):
            raise ValueError("debug-text")

        monkeypatch.setattr(controls, "check", unavailable)
        after, failed = trigger()
        assert after == decision and failed["state"] == "unavailable"


def test_dashboard_archive_and_local_permissions(tmp_path, monkeypatch):
    saved = load("-repeat")
    monkeypatch.setattr(study, "collect", lambda: saved)
    with client(tmp_path, monkeypatch) as api:
        route = "/api/v1/research/followups"
        payload = {"source": "public-holds"}
        api.headers["Authorization"] = "Bearer reader"
        archive = api.get("/api/v1/dashboard").json()["public_holds"]
        assert archive["archived"] and archive["report"]["id"] == load()["id"]
        assert api.post(route, json=payload).status_code == 403
        api.headers["Authorization"] = "Bearer operator"
        assert api.post(route, json={**payload, "word": "other"}).status_code == 422
        assert api.post(route, json=payload).status_code == 201
        data = api.get("/api/v1/dashboard").json()
        assert data["policy"]["version"] == "v2"
        assert not data["public_holds"]["archived"]
        assert data["public_holds"]["report"] == saved
