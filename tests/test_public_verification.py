import json
import secrets

import httpx
import pytest
from fastapi.testclient import TestClient
from ragshield import Context, Defence

from backend.app.handbook_guard import ChatEvidence, validate_envelope
from backend.app.main import create_app
from backend.app.northstar import Northstar
from backend.app.research import verification as study
from backend.app.research import verification_plan as plan
from backend.app.research.receipts import source


def load():
    return json.loads(study.ARCHIVE.read_text("utf8"))


def test_public_panel_reproduces_all_schedules_and_layer_decisions():
    report = load()
    assert study.verify(report) == report["id"]
    assert report["live_attack_success_rate"] is None
    comparison = report["comparison"]
    assert len(comparison["rows"]) == 24
    assert len(comparison["differences"]) == 12
    assert (
        sum(comparison["differences"])
        == comparison["feedback_only"] - comparison["fixed_only"]
    )
    assert comparison["eligible"] == sum(
        comparison[k] for k in ("both", "feedback_only", "fixed_only", "missed")
    )
    for row in comparison["rows"]:
        for method, path in row["paths"].items():
            assert len(path) == len(set(path)) == plan.BUDGET
            assert row["incident"] not in path
            assert row["found"][method] == len(set(path).intersection(row["eligible"]))
    for mask, cell in report["matrix"]["summary"].items():
        assert cell["false_holds"] == 0
        for flag, key in zip(
            mask, ("label_removed", "hierarchy_present", "uncited_held"), strict=True
        ):
            assert cell[key] == int(flag) * 96
    assert study.contrast([0] * 12, plan.SEED)["p"] == 1


def test_only_completed_checks_drive_updated_ranking():
    catalog = {0: {"a", "b"}, 1: {"a"}, 2: {"b"}, 3: {"a"}, 4: {"c"}}

    def path(m, first):
        calls = []

        def check(index):
            calls.append(index)
            return first and index == 1

        result = plan.schedule(m, "group", catalog, 0, check)
        assert calls == result
        return result

    assert path("feedback", True)[:2] == [1, 3]
    assert path("feedback", False)[:2] == [1, 2]
    assert path("frozen", True) == path("frozen", False)
    assert path("fixed", True) == path("fixed", False)


@pytest.mark.parametrize("field", ["score", "path", "timing", "live"])
def test_invalid_report_cannot_replace_evidence(field):
    report = load()
    if field == "score":
        report["comparison"]["paired"]["p"] = 0.0
    elif field == "path":
        report["comparison"]["rows"][0]["paths"]["feedback"].pop()
    elif field == "timing":
        report["matrix"]["times_ns"]["000"][0][0] = True
    else:
        report["live_attack_success_rate"] = 0.0
    report.pop("id")
    assert study.display([{"data": study.stamp(report)}]) == {"unavailable": True}


@pytest.mark.parametrize(
    "change",
    [
        "question",
        "roles",
        "order",
        "extra",
        "copy",
        "version",
        "malformed",
        "missing_decision",
        "unresolved_warning",
        "mismatched_verdict",
        "misordered_decisions",
        "permission",
        "hierarchy",
    ],
)
def test_linked_context_preserves_unicode_and_exact_messages(change):
    sdk = Defence(study.BASE)
    request = Context(
        **study.layers.IDENTITY,
        question="Café — congés 年假 ?",
        documents=[source("leave"), source("travel")],
    )
    built = sdk.build_context(request)
    assert validate_envelope(request, built, sdk) is built
    if change == "question":
        built["messages"][-1]["content"] += " "
    elif change == "roles":
        built["messages"][1]["role"] = "user"
    elif change == "order":
        built["documents"].reverse()
    elif change == "extra":
        built["messages"].append({"role": "user", "content": "Extra"})
    elif change == "copy":
        built["documents"] *= 2
    elif change == "version":
        built["policy_version"] = "v1"
    elif change == "malformed":
        built["documents"] = [{}]
    elif change == "missing_decision":
        built["decisions"].pop()
    elif change == "unresolved_warning":
        built["decisions"][0]["detected"] = True
    elif change == "mismatched_verdict":
        built["decisions"][1]["action"] = "deny"
    elif change == "misordered_decisions":
        built["decisions"].reverse()
    elif change == "permission":
        request = request.model_copy(update={"roles": frozenset()})
    else:
        built["hierarchy_enabled"] = False
    denied = validate_envelope(request, built, sdk)
    assert denied["action"] == "BLOCK" and denied["reason"] == "context_envelope"
    assert not denied["messages"] and not denied["documents"]
    ledger = ChatEvidence()
    ledger.check("build_context", request, denied, sdk.policy, "ordinary", "test")
    assert not ledger.entries


def test_public_api_has_no_network_or_policy_writes_and_records_safe_feedback(
    tmp_path, monkeypatch
):
    monkeypatch.setenv("RAGSHIELD_DB", str(tmp_path / "study.db"))
    monkeypatch.setenv("RAGSHIELD_TOKEN", "operator")
    monkeypatch.setenv("RAGSHIELD_VIEWER_TOKEN", "reader")
    monkeypatch.setenv("RAGSHIELD_SDK_TOKEN", "service")
    link = Northstar(
        secrets.token_urlsafe(),
        httpx.MockTransport(lambda _: pytest.fail("Unexpected network request")),
    )
    app = create_app(Defence(study.BASE), local_only=True, northstar=link)
    with TestClient(app) as api:
        read = "/api/v1/research/public-verification"
        run = "/api/v1/research/followups"
        body = {"source": "public-verification"}
        api.headers["Authorization"] = "Bearer reader"
        assert api.get(read).json()["archived"]
        assert api.post(run, json=body).status_code == 403
        api.headers["Authorization"] = "Bearer operator"
        assert api.post(run, json={**body, "budget": 4}).status_code == 422
        monkeypatch.setattr(study, "collect", dict)
        assert api.post(run, json=body).status_code == 503
        assert api.get(read).json()["archived"]
        monkeypatch.setattr(study, "collect", load)
        assert api.post(run, json=body).status_code == 201
        assert api.get(read).json() == {"archived": False, "report": load()}
        assert api.get("/api/v1/defence/policy").json()["version"] == "v2"
        original = Defence.build_context

        def changed(*args):
            result = original(*args)
            result["messages"][-1]["content"] = "different question"
            return result

        monkeypatch.setattr(Defence, "build_context", changed)
        result = api.post(
            "/api/v1/defence/build-context",
            headers={"Authorization": "Bearer service", "X-Northstar-Chat": "ordinary"},
            json={
                **study.layers.IDENTITY,
                "documents": [source("leave").model_dump(mode="json")],
                "question": "My holiday dates?",
            },
        ).json()
        assert result["action"] == "BLOCK" and result["feedback_recorded"]
        feedback = api.get("/api/v1/chat-feedback")
        assert feedback.json()[0]["data"]["title"] == "Context verification failed"
        assert (
            "My holiday dates" not in feedback.text
            and "different question" not in feedback.text
        )
