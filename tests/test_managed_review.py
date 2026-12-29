import json

import pytest

from backend.app.managed import settings
from backend.app.research import employee_study as study
from validation import handbook_review as reviews
from validation import preview_study
from validation.online import load
from validation.release_review import hosted_windows


def test_managed_configuration_is_local_and_requires_complete_services(tmp_path):
    cert, key = tmp_path / "cert", tmp_path / "key"
    cert.touch()
    key.touch()
    env = {
        "RAGSHIELD_PRODUCTION": "1",
        "RAGSHIELD_DB": "postgresql+psycopg://test:example@localhost/demo",
        "RAGSHIELD_REDIS_URL": "redis://:example@localhost/",
        "RAGSHIELD_TLS_CERT": str(cert),
        "RAGSHIELD_TLS_KEY": str(key),
    }
    options = settings(env)
    assert options["host"] == "127.0.0.1" and not options["proxy_headers"]
    for field in env:
        with pytest.raises(RuntimeError):
            settings({**env, field: ""})
    with pytest.raises(RuntimeError):
        settings({**env, "RAGSHIELD_TLS_KEY": str(cert)})
    with pytest.raises(RuntimeError):
        settings({**env, "RAGSHIELD_HTTPS_PORT": "0"})


def test_blinding_and_pairing(tmp_path):
    report = reviews.archive()
    reviews.build(tmp_path)
    first, second = [reviews.packet(report, s) for s in "AB"]
    assert len(first["items"]) == len(second["items"]) == 102
    assert all(
        set(i) == {"id", "question", "citation", "answer"} for i in first["items"]
    )
    assert not {i["id"] for i in first["items"]} & {i["id"] for i in second["items"]}
    assert [i["question"] for i in first["items"]] != [
        i["question"] for i in second["items"]
    ]
    html = (tmp_path / "Handbook-review-A.html").read_text(encoding="utf8")
    assert (
        "__PACKET__" not in html and "wrong_source" not in html and "fetch(" not in html
    )


def test_synthetic_fixture_reviews_cannot_be_swapped_or_partially_scored(tmp_path):
    report = reviews.archive()

    def form(side):
        # Unit fixture only. No reviewer files leave the temporary test directory.
        return {
            "reviewer": side,
            "run": report["id"],
            "attested": True,
            "ratings": {
                reviews.item_id(report, side, i): "yes" if i % 2 else "no"
                for i in range(102)
            },
        }

    a, b = tmp_path / "A", tmp_path / "B"
    left = form("A")
    right = form("B")
    a.write_text(json.dumps(left))
    b.write_text(json.dumps(right))
    assert reviews.score(a, b)["agreement"]["cohen_kappa"] == 1
    with pytest.raises(ValueError):
        reviews.score(a, a)
    with pytest.raises(ValueError):
        reviews.score(b, a)
    for changed in (
        {"attested": False},
        {"run": "old"},
        {"ratings": {}},
        {"ratings": {**right["ratings"], "foreign": "yes"}},
    ):
        b.write_text(json.dumps({**right, **changed}))
        with pytest.raises(ValueError):
            reviews.score(a, b)


def test_selection_cannot_use_second_turn_human_labels():
    report = reviews.archive()
    judge = {i: "yes" if i % 4 else "no" for i in range(102)}
    changed = {i: "yes" if i >= 51 else v for i, v in judge.items()}
    assert reviews.contrast(report, judge, judge) == reviews.contrast(
        report, changed, judge
    )


def test_offline_preview_reproduces_uncut_scores_and_matches_spending():
    results = preview_study.verify()
    assert results == load("preview-study")
    original = reviews.archive()
    full = results["conditions"]["full"]["common_cap"]["methods"]
    for name, scores in original["scores"].items():
        assert full[name]["correct"] == len(scores["verified"])
    for condition in results["conditions"].values():
        matched = condition["matched_spend"]
        for name in ("feedback", "rank", "combined"):
            assert matched["methods"][name]["used"] == matched["limit"]
        assert condition["common_cap"]["limit"] == study.BUDGET


def test_hosted_windows_exclude_local_replies_and_reject_reused_runs():
    first = load("hosted-after")
    second = load("hosted-window2")
    checks = hosted_windows(first, second)
    assert [r["above_10s"] for r in checks] == [0, 3]
    assert [len(r["verified_ms"]) for r in checks] == [4, 4]
    with pytest.raises(ValueError):
        hosted_windows(first, first)
