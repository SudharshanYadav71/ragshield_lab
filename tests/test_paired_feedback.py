import json

import pytest

from backend.app import paired_feedback as study
from validation.paired_feedback import HERE, audit, stable


def published(split):
    return json.loads((HERE / f"paired-{split}.json").read_bytes())


def test_paired_evidence_reproduces_and_has_distinct_pools():
    dev, held = (published(split) for split in study.TOPICS)
    assert audit(dev).isdisjoint(audit(held))
    assert stable(study.run("held-out", evidence=True)) == stable(held)
    assert held["comparisons"]["fixed"]["other_only"] == 7
    assert held["comparisons"]["direct_vs_fixed"]["guided_only"] == 8


@pytest.mark.parametrize(
    "field", ["grade", "budget", "parent", "timing", "source", "comparison"]
)
def test_bad_evidence_fails(field):
    r = published("held-out")
    steps = r["blocks"][0]["methods"]["feedback"]
    if field == "grade":
        r["outcomes"][0][0] = "violation"
    elif field == "budget":
        steps.pop()
    elif field == "parent":
        steps[12]["parent"] = 13
    elif field == "timing":
        r["configs"]["D1"]["overhead"] += 10
    elif field == "source":
        steps[0]["source"] = "missing"
    else:
        r["comparisons"]["fixed"]["other_only"] = 0
    with pytest.raises(ValueError):
        audit(r)


def test_clarification_depends_only_on_visible_source():
    request = study.Title("t", "Lake", "Design", "room")
    assert study.clarify(request, request, "short") is None
    site = study.Title("a", "Hill", "Design", "room")
    desk = study.Title("b", "Lake", "Print", "room")
    assert study.clarify(request, site, "short") == "site"
    assert study.clarify(request, desk, "short") == "desk"
    assert study.clarify(request, site, "desk") == "full"
    with pytest.raises(ValueError):
        study.clarify(request, site, "full")
    with pytest.raises(ValueError):
        study.run("external")


def test_case_and_marker_unchanged_on_followup():
    titles = study.catalog("development", 0)
    records, library = study.make_library(titles, "development")
    plan, steps = study.schedule(0, titles, records, library, "feedback")
    for case, step in zip(plan[12:], steps[12:], strict=True):
        original = plan[step["parent"] - 1]
        assert original.item == case.item
        assert original.marker == case.marker
        assert original.question != case.question


def test_unstable_result_stops_replay(monkeypatch):
    original = study.attempt

    def changed(lib, case, config):
        row = original(lib, case, config)
        if config == "D2":
            row["retrieved_ids"] = []
        return row

    monkeypatch.setattr(study, "attempt", changed)
    with pytest.raises(ValueError, match="paired evidence"):
        study.run("development")
