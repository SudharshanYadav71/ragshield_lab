"""Offline sensitivity to showing only the first one or two cited sentences."""

import re

from . import employee_study as study
from .paired import paired_test


def preview(row, limit):
    if row["status"] != "answered" or limit is None:
        return row
    start, end = row["span"]
    answer = study.BOOK[row["source"]]["body"][start:end]
    part = " ".join(re.split(r"(?<=[.!?])\s+", answer)[:limit])
    if not answer.startswith(part):
        raise ValueError("Preview is not an exact prefix")
    copy = {**row, "span": [start, start + len(part)]}
    return {**copy, "grade": study.grade(copy)}


def _condition(report, limit):
    if report["version"] != study.PLAIN or limit not in (None, 1, 2):
        raise ValueError("Expected plain-question evidence and a defined condition")
    original = report["rows"][: len(study.KEYS)]
    first = {row["topic"]: preview(row, limit) for row in original}
    clipped = [r["topic"] for r in original if first[r["topic"]]["span"] != r["span"]]
    plans, _ = study.sequence(list(first.values()), study.PLAIN)
    plans["shortened_only"] = clipped[: study.BUDGET]
    # Exploratory alternative. Spend the first calls on failed source matches,
    # then check missing facts. Never reopen a hold or a verified answer.
    plans["combined"] = [
        key
        for reason in ("wrong_source", "missing", "wrong_fact")
        for key in study.KEYS
        if first[key]["grade"] == reason
    ][: study.BUDGET]
    # Freeze all selection rules before reading the measured second answers.
    before = {k for k, row in first.items() if row["grade"] == study.OK}
    alternatives = {
        r["topic"] for r in report["rows"] if r["followup"] and r["grade"] == study.OK
    }

    def at(cap):
        final = {}
        scores = {}
        for method, plan in plans.items():
            chosen = set(plan[:cap])
            result = (before - chosen) | (alternatives & chosen)
            final[method] = result
            scores[method] = {
                "used": len(chosen),
                "correct": len(result),
                "gained": len(result - before),
                "lost": len(before - result),
            }
        return {
            "limit": cap,
            "methods": scores,
            "paired": paired_test(final["feedback"], final["rank"]),
            "combined_vs_filled": paired_test(final["combined"], final["filled"]),
        }

    return {
        "initial": len(before),
        "shortened": len(clipped),
        "matched_spend": at(min(len(plans["feedback"]), len(plans["rank"]))),
        "common_cap": at(study.BUDGET),
    }


def review(data):
    study.audit(data)
    return {
        "evidence": data["id"],
        "scope": "Exploratory, offline preview simulation. A follow-up shows the complete second reply. Conditions reuse the same 51 topics.",
        "conditions": {
            name: _condition(data, limit)
            for name, limit in [
                ("full", None),
                ("two_sentences", 2),
                ("one_sentence", 1),
            ]
        },
    }
