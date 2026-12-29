"""Verify the prospective handbook comparison, repeat and optional repair check offline."""

import argparse
import json
from datetime import datetime
from pathlib import Path

from backend.app.research import fact_protocol, fact_review, guard_review
from backend.app.research.release_review import movement
from validation.online import load
from validation.paired import check_sources


def describe(report):
    trial = fact_review.describe(report)
    return {
        "id": report["id"],
        "revision": report["revision"],
        "engine": report["engine"],
        "started": report["started"],
        "attempts": report["attempts"],
        "initial": report["initial"],
        **report["analysis"],
        "guard": {k: v for k, v in trial.items() if k not in ("details", "id")},
    }


def compare_repair(original, repeat, current):
    fact_review.check(current)
    if any(
        original[k] != current[k]
        for k in ("catalog", "policy", "engine", "version", "budget")
    ):
        raise ValueError("Different catalog, policy or search engine")
    if current["revision"] == original["revision"]:
        raise ValueError("Expected a new build for regression verification")
    if datetime.fromisoformat(current["started"]) <= datetime.fromisoformat(
        repeat["started"]
    ):
        raise ValueError("The repair check must follow both original runs")
    traces = {r["trace"] for report in (original, repeat) for r in report["rows"]}
    if traces.intersection(r["trace"] for r in current["rows"]):
        raise ValueError("Reused earlier observation")

    def passed(report, followup):
        return {
            r["topic"]
            for r in report["rows"]
            if r["followup"] is followup and r["grade"] == "verified"
        }

    return {
        "scope": "Regression on questions used to repair routing. Excluded from the primary study.",
        "first_answers": movement(passed(original, False), passed(current, False)),
        "alternate_answers": movement(passed(original, True), passed(current, True)),
        "after_feedback": movement(
            original["scores"]["feedback"]["verified"],
            current["scores"]["feedback"]["verified"],
        ),
    }


def hosted_observations(repair, reports):
    """Check two separate hosted observations without treating retries as new topics."""
    results = []
    seen = {row["trace"] for row in repair["rows"]}
    started = datetime.fromisoformat(repair["started"])
    for report in reports:
        guard_review.audit(report)
        observed = datetime.fromisoformat(report["started"])
        if (
            report["revision"] != repair["revision"]
            or report["policy"]["version"] != repair["policy"]
            or report["mode"] != "protected"
            or "previous" in report
            or observed <= started
            or any(
                report[k] != reports[0][k]
                for k in ("policy", "requested_model", "catalog", "version")
            )
        ):
            raise ValueError("Incompatible or repeated hosted observation")
        records = report["reports"] + report["local_followups"]
        if "interruption" in report:
            records.append(report["interruption"])
        for record in records:
            for row in record["rows"]:
                if row["trace"] in seen:
                    raise ValueError("Duplicate trace in hosted observations")
                seen.add(row["trace"])
        started = observed
        results.append(
            {
                "id": report["id"],
                "model": report["requested_model"],
                "interruption": report.get("interruption", {}).get("error"),
                "outcomes": {r["topic"]: r["status"] for r in report["reports"]},
                **report["analysis"]["live"],
            }
        )
    return results


def verify(northstar=None, repair=None, hosted=False):
    if hosted and repair is None:
        raise ValueError("The hosted observations require a matching repair report")
    first = load(fact_protocol.VERSION)
    repeat = load(fact_protocol.VERSION + "-repeat")
    result = {
        "primary": describe(first),
        "repeat": fact_review.stability(first, repeat),
        "repeat_initial": repeat["initial"],
        "repeat_comparison": repeat["analysis"]["paired"],
    }
    measured = first
    if repair is not None:
        measured = json.loads(repair.read_text(encoding="utf-8-sig"))
        result["regression"] = compare_repair(first, repeat, measured)
        result["later_run"] = describe(measured)
        if hosted:
            result["hosted"] = hosted_observations(
                measured,
                [load("second-facts-hosted"), load("second-facts-hosted-repeat")],
            )
    if northstar:
        check_sources(northstar, measured["engine"], measured["revision"])
    return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--northstar", type=Path)
    parser.add_argument("--repair", type=Path)
    parser.add_argument(
        "--hosted",
        action="store_true",
        help="Audit both saved free-model observations offline",
    )
    args = parser.parse_args()
    if args.hosted and not args.repair:
        parser.error("--hosted requires --repair")
    print(
        json.dumps(
            verify(args.northstar, args.repair, args.hosted), indent=2, allow_nan=False
        )
    )
