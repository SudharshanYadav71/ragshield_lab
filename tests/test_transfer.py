import json
import secrets

import httpx
import pytest
from cryptography.fernet import Fernet

from backend.app.managed import preflight
from backend.app.research import autonomous, fact_review, guard_review
from validation import transfer, transfer_review
from validation.https_check import certificate
from validation.online import load


def test_original_comparison_kept_separate_from_known_repairs():
    baseline, first, repair = [
        load("transfer-" + suffix) for suffix in ("before", "after", "final")
    ]
    result = transfer.compare(baseline, first)
    assert len(result["pilot"]["gained"]) == 4
    paired = result["confirmation"]
    assert paired["before"]["unsupported_answer"] == 7
    assert paired["after"] == {
        "abstained": 8,
        "verified": 14,
        "missing": 1,
        "wrong_source": 1,
    }
    assert len(paired["gained"]) == 7 and paired["lost"] == []
    assert paired["sign_p"] == 0.015625
    assert transfer.compare(first, repair)["confirmation"]["after"] == {
        "verified": 16,
        "abstained": 8,
    }
    assert not transfer.audit(baseline) & transfer.audit(repair)
    with pytest.raises(ValueError):
        transfer.compare(first, first)
    hosted = load("transfer-hosted")
    guard_review.audit(hosted)
    assert (
        hosted["mode"] == "protected"
        and hosted["policy"]["version"] == repair["policy"]
    )
    assert hosted["revision"] == repair["revision"]
    assert hosted["analysis"]["live"]["verified"] == 4
    assert all(r["rows"][1]["mode"] == "openrouter" for r in hosted["reports"])
    repeat = load("transfer-hosted-repeat")
    guard_review.audit(repeat)
    assert (
        repeat["revision"] == repair["revision"]
        and repeat["policy"] == hosted["policy"]
    )
    assert repeat["analysis"]["live"]["verified"] == 4
    assert repeat["started"] > hosted["started"]
    assert all(
        "interruption" not in run and "previous" not in run for run in (hosted, repeat)
    )
    traces = [
        r["trace"]
        for run in (hosted, repeat)
        for b in run["reports"]
        for r in b["rows"]
    ]
    assert len(set(traces)) == len(traces) == 16
    known = load("transfer-regression")
    fact_review.check(known)
    assert known["revision"] == repair["revision"]
    assert len(known["rows"]) == 102 and all(
        r["grade"] == "verified" for r in known["rows"]
    )


@pytest.mark.parametrize(
    "key,value",
    [("grade", "missing"), ("guard", "review"), ("case", "pilot-01"), ("topic", None)],
)
def test_reject_changed_confirmation_evidence(key, value):
    observed = load("transfer-final")
    observed["splits"]["confirmation"][0][key] = value
    observed.pop("id")
    with pytest.raises(ValueError):
        transfer.audit(autonomous.stamp(observed))


def test_independent_form_grading_uses_one_build_and_separate_reviewers(tmp_path):
    report = transfer_review.review_set()
    assert report["id"] == load("transfer-after")["id"]
    files = []
    for reviewer in ("A", "B"):
        sample = transfer_review.packet(report, reviewer)
        assert len(sample["items"]) == 24 and sample["judgeAbstentions"]
        assert all(
            set(item) == {"id", "question", "citation", "answer"}
            for item in sample["items"]
        )
        fixture = {
            "reviewer": reviewer,
            "attested": True,
            "run": report["id"],
            "ratings": {item["id"]: "yes" for item in sample["items"]},
        }
        if reviewer == "B":
            fixture["ratings"][sample["items"][0]["id"]] = "no"
        path = tmp_path / (reviewer + ".json")
        path.write_text(json.dumps(fixture), encoding="utf8")
        files.append(path)
    scores = transfer_review.score(*files)
    assert scores["agreement"]["agreement"] == 23 / 24
    assert scores["reviewer_B_accepted"] == 23
    with pytest.raises(ValueError):
        transfer_review.score(files[0], files[0])
    with pytest.raises(ValueError):
        transfer_review.score(*reversed(files))


def test_only_known_provider_outcomes_can_be_reported():
    def reason(code, status=502):
        return autonomous.provider_reason(
            httpx.Response(status, headers={"X-Northstar-Outcome": code})
        )

    assert reason("private details") is None
    assert reason("model_mismatch", 429) is None
    assert reason("invalid_selection") == "invalid_selection"
    record = load("second-facts-hosted")["reports"][-1]
    record.pop("id")
    autonomous.audit_control(
        autonomous.stamp({**record, "provider_reason": "invalid_selection"})
    )
    with pytest.raises(ValueError):
        autonomous.audit_control(
            autonomous.stamp({**record, "provider_reason": "arbitrary"})
        )
    report = load("second-facts-hosted")
    del report["interruption"]
    assert guard_review.resumable(report)
    report["reports"][-1]["provider_reason"] = "model_mismatch"
    assert not guard_review.resumable(report)


def test_managed_preflight_is_offline_and_validates_matching_files(
    tmp_path, monkeypatch
):
    cert, key = certificate(tmp_path)
    token = secrets.token_urlsafe()
    config = {
        "PRODUCTION": "1",
        "TENANT": "test",
        "TOKEN": token,
        "SIGNING_KEY": secrets.token_urlsafe(),
        "DATA_KEY": Fernet.generate_key().decode(),
        "DB": "postgresql+psycopg://test:fixture@127.0.0.1:1/lab",
        "REDIS_URL": "redis://:fixture@127.0.0.1:1/0",
        "TLS_CERT": str(cert),
        "TLS_KEY": str(key),
    }
    for name, value in config.items():
        monkeypatch.setenv("RAGSHIELD_" + name, value)
    assert preflight()["host"] == "127.0.0.1"
    for name, bad in [
        ("DATA_KEY", "invalid"),
        ("SIGNING_KEY", token),
        ("REQUESTS_PER_MINUTE", "0"),
        ("DB", "postgresql+psycopg://test:fixture@localhost:invalid/lab"),
    ]:
        with monkeypatch.context() as patch:
            patch.setenv("RAGSHIELD_" + name, bad)
            with pytest.raises(RuntimeError) as error:
                preflight()
            assert token not in str(error.value) and "fixture" not in str(error.value)
    second = tmp_path / "other"
    second.mkdir()
    monkeypatch.setenv("RAGSHIELD_TLS_KEY", str(certificate(second)[1]))
    with pytest.raises(RuntimeError, match="matching"):
        preflight()
