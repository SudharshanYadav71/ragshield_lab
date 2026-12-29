"""Decision rules for the second-fact employee study, frozen before collection."""

import json
from pathlib import Path

from .answer_study import OK, fingerprint
from .paired import paired_test

VERSION = "second-facts-v1"
CASES = json.loads(Path(__file__).with_name("second_facts.json").read_text("utf8"))
CAP = 16


def catalog(book, variants):
    old = {s["question"].casefold() for s in book.values()} | {
        q.casefold() for q in variants.values()
    }
    seen = set()
    if CASES.keys() != book.keys():
        raise ValueError("Incomplete second-fact catalog")
    for key, (fact, first, second) in CASES.items():
        if (
            not fact
            or fact not in book[key]["body"]
            or fact.casefold() == book[key]["fact"].casefold()
        ):
            raise ValueError("Use another verified fact from this article")
        for text in (first, second):
            if (
                not text.strip()
                or text.casefold() in old | seen
                or "handbook topic:" in text.casefold()
            ):
                raise ValueError("Duplicate question or article hint")
            seen.add(text.casefold())
    return fingerprint([VERSION, book, CASES, CAP])


def observable(rows):
    """Select without the reference fact, target article or first grade."""
    if any(r["followup"] for r in rows):
        raise ValueError("Expected only initial observations")
    empty = [r["topic"] for r in rows if r["status"] == "no_evidence"]
    uncertain = [
        r["topic"]
        for r in rows
        if r["status"] == "answered" and len(set(r["retrieved"])) >= 3
    ]
    return (empty + uncertain)[:CAP]


def schedule(rows):
    if len(rows) != len(CASES) or {r["topic"] for r in rows} != CASES.keys():
        raise ValueError("Incomplete first pass")
    review = observable(rows)
    eligible = [r for r in rows if r["status"] != "withheld"]
    guided = [
        r["topic"]
        for reason in ("wrong_source", "missing", "wrong_fact")
        for r in eligible
        if r["grade"] == reason
    ][:CAP]
    order = [r["topic"] for r in eligible]
    misses = [r["topic"] for r in eligible if r["retrieved"][:1] != [r["topic"]]]
    k = len(guided)
    plans = {
        "feedback": guided,
        "rank": (misses + [t for t in order if t not in misses])[:k],
        "rank_stop": misses[:CAP],
        "fixed": order[:k],
        "observable": review,
    }
    # Collect remaining eligible pairs for blind review only after the scheduled calls.
    priority = list(dict.fromkeys([t for p in plans.values() for t in p] + order))
    return plans, priority


def summary(rows, plans):
    first = {r["topic"]: r for r in rows if not r["followup"]}
    later = {r["topic"]: r for r in rows if r["followup"]}
    base = {k for k, r in first.items() if r["grade"] == OK}
    measured = {}
    results = {}
    for method, plan in plans.items():
        final = (base - set(plan)) | {k for k in plan if later[k]["grade"] == OK}
        results[method] = final
        measured[method] = {
            "calls": len(plan),
            "correct": len(final),
            "gained": sorted(final - base),
            "lost": sorted(base - final),
        }
    return {
        "methods": measured,
        "paired": paired_test(results["feedback"], results["rank"]),
        "difference_pp": round(
            100 * (len(results["feedback"]) - len(results["rank"])) / len(first), 2
        ),
        "scheduled": len({key for plan in plans.values() for key in plan}),
        "eligible_pairs": len(later),
    }
