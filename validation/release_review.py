"""Offline replay of the release evidence, optionally checking Northstar source."""

import argparse
import json
from pathlib import Path

from backend.app.research import employee_study, guard_review, linked_retest
from backend.app.research.release_review import advice, compare
from validation.online import load
from validation.paired import check_sources


def verify(northstar=None):
    titled = load("employee-study-after")
    change = compare(titled)
    plain = load(employee_study.PLAIN)
    employee_study.audit(plain)
    repeat = load(employee_study.PLAIN + "-repeat")
    employee_study.audit(repeat)

    def observations(report):
        return [
            {k: v for k, v in row.items() if k not in ("ns", "trace")}
            for row in report["rows"]
        ]

    if plain["version"] != repeat["version"] or repeat["started"] <= plain["started"]:
        raise ValueError("Expected a distinct later plain-question run")
    repeated = observations(plain) == observations(repeat)
    replay = advice(plain)
    linked = load("linked-retest-after")
    linked_retest.audit(linked)
    hosted = load("hosted-after")
    guard_review.audit(hosted)
    active = linked["policies"]["active"]
    if (
        plain["version"] != employee_study.PLAIN
        or linked["version"] != linked_retest.VERSION
        or active["version"] != titled["policy"]
        or plain["policy"] != titled["policy"]
        or any(active.get(k) != v for k, v in hosted["policy"].items())
        or hosted["mode"] != "protected"
        or "previous" in hosted
        or any(
            r["revision"] != titled["revision"] for r in (linked, plain, hosted, repeat)
        )
        or any(r["engine"] != titled["engine"] for r in (linked, plain, repeat))
    ):
        raise ValueError("Mismatched Northstar evidence")
    if northstar:
        check_sources(northstar, titled["engine"], titled["revision"])
    traces = [
        row["trace"] for report in (titled, plain, repeat) for row in report["rows"]
    ]
    traces.extend(
        row[arm]["trace"]
        for batch in linked["rounds"]
        for row in batch
        for arm in linked_retest.ARMS
    )
    batches = [*hosted["reports"], *hosted["local_followups"]]
    if hosted["interruption"]:
        batches.append(hosted["interruption"])
    traces.extend(row["trace"] for batch in batches for row in batch["rows"])
    if len(set(traces)) != len(traces):
        raise ValueError("Reused trace across runs")
    return {
        "revision": titled["revision"],
        "unique_traces": len(traces),
        "initial_change": change["initial"],
        "after_feedback": change["methods"]["feedback"],
        "plain": {
            "same_observations_on_repeat": repeated,
            "repeat_initial": repeat["initial"],
            "exploratory": {
                k: replay[k]
                for k in ("before", "after", "gained", "lost", "extra_losses")
            },
            "initial": plain["initial"],
            "requests": plain["attempts"],
            "curve": [
                {k: v for k, v in row.items() if k != "random_at_feedback_spend"}
                for row in plain["curve"]
            ],
            "versus_rank": plain["comparison"],
            "unresolved": sorted(
                set(employee_study.KEYS) - set(plain["scores"]["feedback"]["verified"])
            ),
        },
        "paired": {
            "attempts": linked["attempts"],
            "repeatable": linked["repeatable"],
            "verified_by_round": [
                {
                    name: {
                        arm: len(method[arm]["verified"]) for arm in linked_retest.ARMS
                    }
                    for name, method in summary["results"].items()
                }
                for summary in linked["summaries"]
            ],
            "advice": linked["advice"],
        },
        "hosted": {
            "model": hosted["requested_model"],
            "interruption": (hosted["interruption"] or {}).get("error"),
            **hosted["analysis"]["live"],
        },
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--northstar", type=Path)
    print(json.dumps(verify(parser.parse_args().northstar), indent=2))
