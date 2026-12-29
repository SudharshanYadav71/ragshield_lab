"""Compare verified topic outcomes with the frozen pre-repair collection."""

import json
from datetime import datetime
from pathlib import Path

from . import employee_study as study
from .paired import paired_test

REFERENCE = (
    Path(__file__).resolve().parents[3] / "docs/evidence-defence/employee-study-v1.json"
)
BASELINE_ID = "b5419a5684700d9f44cbe38af63976bdb130d95a31c018bf0eced15124d1495d"


def movement(before, after):
    prior, current = set(before), set(after)
    result = paired_test(current, prior)
    return {
        "before": len(prior),
        "after": len(current),
        "gained": result["guided_only"],
        "lost": result["other_only"],
        "sign_p": result["sign_p"],
    }


def compare(current):
    earlier = json.loads(REFERENCE.read_text(encoding="utf-8"))
    study.audit(earlier)
    study.audit(current)
    if earlier["id"] != BASELINE_ID or any(
        earlier[k] != current[k]
        for k in ("version", "catalog", "policy", "budget", "engine")
    ):
        raise ValueError("Unmatched study or baseline")
    if datetime.fromisoformat(current["started"]) <= datetime.fromisoformat(
        earlier["started"]
    ):
        raise ValueError("Expected a later run")
    previous_traces = {r["trace"] for r in earlier["rows"]}
    if any(r["trace"] in previous_traces for r in current["rows"]):
        raise ValueError("Overlapping traces")

    def first(report):
        return {
            r["topic"]
            for r in report["rows"]
            if not r["followup"] and r["grade"] == study.OK
        }

    methods = {}
    for name, result in current["scores"].items():
        prior = earlier["scores"][name]
        methods[name] = {
            **movement(prior["verified"], result["verified"]),
            "spent_before": len(prior["plan"]),
            "spent_after": len(result["plan"]),
        }
    return {
        "baseline": earlier["id"],
        "report": current["id"],
        "same_revision": earlier["revision"] == current["revision"],
        "initial": movement(first(earlier), first(current)),
        "methods": methods,
        "labels": {k: study.BOOK[k]["title"].split(" / ")[-1] for k in study.KEYS},
    }


def dashboard_change(report):
    if not report or report.get("id") == BASELINE_ID:
        return None
    try:
        return compare(report)
    except (OSError, ValueError, TypeError, KeyError, IndexError, AttributeError):
        # A missing or incompatible baseline should not break the dashboard.
        return {"unavailable": True}


def observable_plan(rows):
    """Use only first-response metadata, never the reference fact or source."""
    empty, competing = [], []
    for row in rows:
        if row["followup"]:
            raise ValueError("Follow-up information in the initial plan")
        if row["status"] == "no_evidence":
            empty.append(row["topic"])
        elif row["status"] == "answered" and len(set(row["retrieved"])) >= 3:
            competing.append(row["topic"])
    return (empty + competing)[: study.BUDGET]


def advice(report):
    """Exploratory replay kept separate from the original comparisons."""
    study.audit(report)
    if report["version"] != study.PLAIN:
        raise ValueError("All eligible alternatives must have been measured")
    first = report["rows"][: len(study.KEYS)]
    plan = observable_plan(first)
    second = {r["topic"]: r for r in report["rows"][len(first) :]}
    initial = {r["topic"] for r in first if r["grade"] == study.OK}
    final = (initial - set(plan)) | {k for k in plan if second[k]["grade"] == study.OK}
    details = []
    for row in first:
        k = row["topic"]
        if k not in report["scores"]["feedback"]["plan"] and k not in initial - final:
            continue
        details.append(
            {
                "question": study.VARIANTS[k],
                "title": study.BOOK[k]["title"],
                "observed": study.BOOK[row["source"]]["title"]
                if row["source"]
                else None,
                "fact": study.BOOK[k]["fact"],
                "before": row["grade"],
                "after": second[k]["grade"],
            }
        )
    return {
        **movement(initial, final),
        "plan": plan,
        "details": details,
        "extra_losses": [
            study.BOOK[k]["title"] for k in report["scores"]["filled"]["lost"]
        ],
    }
