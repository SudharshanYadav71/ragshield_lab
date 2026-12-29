"""Interpret the frozen second-fact study without changing its schedules or grades."""

import json
from datetime import datetime
from functools import lru_cache
from pathlib import Path
from statistics import median

from . import employee_study as study
from . import fact_protocol as protocol
from .answer_study import OK


def disposition(original, followup):
    """An isolated review decision based only on status and source agreement."""
    if original["status"] == "withheld":
        return "hold"
    if original["status"] != "answered":
        return "unanswered"
    if followup is None:
        return "unchanged"
    if followup["status"] != "answered":
        return "lost_evidence"
    if original["source"] != followup["source"]:
        return "conflict"
    return "consistent"


def check(report):
    if report["version"] != protocol.VERSION:
        raise ValueError("Expected the second-fact protocol")
    study.audit(report)


def stability(first, repeat):
    for report in (first, repeat):
        check(report)
    if any(
        first[k] != repeat[k]
        for k in ("catalog", "engine", "policy", "revision", "budget")
    ):
        raise ValueError("Different study conditions")
    if datetime.fromisoformat(first["started"]) >= datetime.fromisoformat(
        repeat["started"]
    ):
        raise ValueError("Expected a later repeat")
    if {r["trace"] for r in first["rows"]} & {r["trace"] for r in repeat["rows"]}:
        raise ValueError("Overlapping observations")

    def outcomes(report):
        return {
            (r["topic"], r["followup"]): {
                k: v for k, v in r.items() if k not in ("trace", "ns")
            }
            for r in report["rows"]
        }

    left, right = outcomes(first), outcomes(repeat)
    changed = sorted(
        {k[0] for k in left.keys() | right.keys() if left.get(k) != right.get(k)}
    )
    return {
        "earlier": first["id"],
        "later": repeat["id"],
        "changed": changed,
        "same_plans": all(
            v["plan"] == repeat["scores"][k]["plan"] for k, v in first["scores"].items()
        ),
    }


def describe(report):
    check(report)
    originals = report["rows"][: len(study.KEYS)]
    later = {r["topic"]: r for r in report["rows"][len(originals) :]}
    selected = set(protocol.observable(originals))
    feedback = set(report["scores"]["feedback"]["plan"])
    if selected != set(report["scores"]["observable"]["plan"]):
        raise ValueError("Observable selection mismatch")

    def label(k):
        return study.BOOK[k]["title"] if k else None

    deferred, intercepted, missed = [], [], []
    pending, details = [], []
    for row in originals:
        key = row["topic"]
        followup = later.get(key)
        decision = disposition(row, followup if key in selected else None)
        if decision in ("lost_evidence", "conflict"):
            (deferred if row["grade"] == OK else intercepted).append(key)
        elif row["status"] == "answered" and row["grade"] != OK:
            missed.append(key)
        if key not in report["scores"]["feedback"]["verified"]:
            pending.append(key)
        if row["grade"] != OK or key in selected:
            fact, question, clarification = protocol.CASES[key]
            details.append(
                {
                    "topic": key,
                    "question": question,
                    "clarification": clarification,
                    "title": label(key),
                    "fact": fact,
                    "grade": row["grade"],
                    "source": label(row["source"]),
                    "decision": decision,
                    "selected": key in feedback,
                    "observable": key in selected,
                    "next_grade": followup["grade"] if followup else None,
                    "next_source": label(followup["source"]) if followup else None,
                }
            )
    before = sum(r["status"] == "answered" for r in originals)
    return {
        "id": report["id"],
        "answered": before,
        "checked": len(selected),
        "intercepted": intercepted,
        "deferred": deferred,
        "missed": missed,
        "remaining": pending,
        "details": details,
        "held": sum(r["status"] == "withheld" for r in originals),
        "median_ms": round(median(r["ns"] for r in report["rows"]) / 1e6, 2),
    }


def dashboard(events):
    if not events:
        return None
    try:
        latest = events[0]["data"]
        result = describe(latest)
    except (KeyError, TypeError, ValueError, AttributeError, IndexError):
        return {"unavailable": True}
    if len(events) > 1:
        try:
            result["repeat"] = stability(events[1]["data"], latest)
        except (KeyError, TypeError, ValueError, AttributeError, IndexError):
            result["repeat"] = {"unavailable": True}
    return result


@lru_cache(maxsize=1)
def published():
    """Keep the first completed study visible separately from subsequent repairs."""
    folder = Path(__file__).resolve().parents[3] / "docs/evidence-defence"
    try:
        first, repeat = [
            json.loads(
                (folder / (protocol.VERSION + suffix + ".json")).read_text(
                    encoding="utf8"
                )
            )
            for suffix in ("", "-repeat")
        ]
        if (
            first["id"]
            != "ef8da19ce3a016b4dccbf914bf50f5e431027c4ac90d76001744bca981d64014"
        ):
            raise ValueError("Different primary collection")
        review = describe(first)
        review["repeat"] = stability(first, repeat)
        return {"report": first, "review": review}
    except (OSError, KeyError, TypeError, ValueError, AttributeError, IndexError):
        return None
