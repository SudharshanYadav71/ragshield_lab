"""Paired public-answer checks under independent copies of a demonstration policy."""

import json
from datetime import UTC, datetime
from functools import lru_cache
from pathlib import Path
from statistics import median
from time import perf_counter_ns

from ragshield import Defence

from ..feedback.public_checks import check, rank, sample
from . import employee_study as book
from .answer_study import fingerprint
from .autonomous import stamp
from .linked_retest import BASE
from .paired import paired_test

VERSION = "public-holds-v1"
GROUPS = {
    "primary": [
        "people",
        "manager",
        "service",
        "approved",
        "request",
        "team",
        "portal",
        "business",
        "leave",
        "expenses",
        "identity",
        "project",
        "receipt",
        "employee",
        "badge",
        "device",
        "contact",
        "working",
        "pass",
        "standard",
        "eligible",
        "workplace",
        "submit",
        "desk",
    ],
    "additional": [
        "training",
        "calendar",
        "booking",
        "hours",
        "travel",
        "access",
        "schedule",
        "review",
    ],
}
METHODS = ("fixed", "static", "feedback")
LIMIT = 8


def decision(sdk, key):
    result = check(sdk, sample(key))
    if result not in ("verified", "filter_held"):
        raise ValueError("An unexpected control decision stopped the comparison")
    return result == "filter_held"


def session(method, incident, observe):
    """The only new evidence available to a selector is its own previous decisions."""
    if method not in METHODS or incident not in book.KEYS:
        raise ValueError("Invalid comparison")
    history = {incident: True}
    order = [k for k in book.KEYS if k != incident]
    if method == "static":
        order = rank(history)
    sequence = []
    for i in range(LIMIT):
        key = rank(history)[0] if method == "feedback" else order[i]
        if key in history:
            raise ValueError("Repeated selection")
        held = observe(key)
        history[key] = held
        sequence.append([key, held])
    return sequence


def timed(sdk, keys):
    start = perf_counter_ns()
    holds = {k for k in keys if decision(sdk, k)}
    return holds, perf_counter_ns() - start


def expected_holds(term):
    # Independent audit of the literal-only trial. Never passed to the ranker.
    return {key for key in book.KEYS if term in book.BOOK[key]["body"].lower()}


def scenario(term, base):
    candidate = Defence(BASE.model_copy(update={"sensitive_terms": (term,)}))
    ns = []
    previous = None
    for direction in (1, -1):
        keys = book.KEYS[::direction]
        if direction == 1:
            clear, ref = timed(base, keys)
            holds, trial = timed(candidate, keys)
        else:
            holds, trial = timed(candidate, keys)
            clear, ref = timed(base, keys)
        if clear or (previous is not None and previous != holds):
            raise ValueError("Baseline mismatch or unstable control decisions")
        previous = holds
        ns.append([ref, trial])

    incident = min(holds, key=lambda k: fingerprint(["incident", k]), default=None)
    paths = {}
    if incident:
        for method in METHODS:
            path = session(method, incident, lambda k: decision(candidate, k))
            if any(held != (key in holds) for key, held in path):
                raise ValueError("Follow-up differs from its reference")
            paths[method] = path
    if holds != expected_holds(term):
        raise ValueError("Public output decisions disagree with literal reference")
    return {"held": sorted(holds), "incident": incident, "paths": paths, "ns": ns}


def summarize(rows):
    """Count a distinct article once per setting, never once per timing round."""
    valid = {term: row for term, row in rows.items() if row["incident"]}
    count = len(book.KEYS)
    eligible = sum(len(r["held"]) - 1 for r in valid.values())
    totals = {}
    differences = {}
    for method in METHODS:
        found = {
            term: sum(flag for _, flag in r["paths"][method])
            for term, r in valid.items()
        }
        n = sum(found.values())
        totals[method] = {
            "found": n,
            "missed": eligible - n,
            "recall_pct": round(100 * n / eligible, 2) if eligible else None,
            "by_step": [
                sum(
                    sum(flag for _, flag in r["paths"][method][:i])
                    for r in valid.values()
                )
                for i in range(1, LIMIT + 1)
            ],
        }
        differences[method] = found

    def compare(other):
        delta = {
            k: v - differences[other][k] for k, v in differences["feedback"].items()
        }
        test = paired_test(
            {k for k in delta if delta[k] > 0}, {k for k in delta if delta[k] < 0}
        )
        return {
            **test,
            "ties": sorted(k for k in delta if delta[k] == 0),
            "delta": delta,
        }

    raw = [pair for row in rows.values() for pair in row["ns"]]
    cost = [100 * (t / b - 1) for b, t in raw]
    return {
        "settings": len(rows),
        "incidents": len(valid),
        "eligible": eligible,
        "checks_per_method": LIMIT * len(valid),
        "false_positive_pct": round(
            100 * (eligible + len(valid)) / (len(rows) * count), 2
        ),
        "uniform_expected": round(eligible * LIMIT / (count - 1), 2),
        "methods": totals,
        "versus": {name: compare(name) for name in ("fixed", "static")},
        "timing": {
            "base_us": round(median(b for b, _ in raw) / count / 1000, 2),
            "trial_us": round(median(t for _, t in raw) / count / 1000, 2),
            "median_pct": round(median(cost), 2),
            "range_pct": [round(min(cost), 2), round(max(cost), 2)],
        },
    }


def outcomes(report):
    """Comparison key for independent runs. Timings are observations, not predictions."""
    return fingerprint(
        [
            report["version"],
            report["catalog"],
            report["policy"],
            report["budget"],
            {
                term: {k: v for k, v in row.items() if k != "ns"}
                for term, row in report["rows"].items()
            },
        ]
    )


def assemble(rows, started):
    result = {
        "version": VERSION,
        "catalog": book.catalog(),
        "policy": BASE.version,
        "budget": LIMIT,
        "started": started,
        "topics": len(book.KEYS),
        "rows": rows,
        "summary": {
            name: summarize({term: rows[term] for term in terms})
            for name, terms in GROUPS.items()
        },
    }
    return stamp({**result, "outcomes": outcomes(result)})


def collect():
    started = datetime.now(UTC).isoformat()
    book.catalog()
    base = Defence(BASE)
    if any(decision(base, key) for key in book.KEYS):
        raise ValueError("Public baseline failed")
    rows = {term: scenario(term, base) for terms in GROUPS.values() for term in terms}
    return assemble(rows, started)


def verify(report, *, replay=True):
    """Recheck all paths from recorded references. Offline audit also reruns the SDK."""
    rows = report["rows"]
    started = report["started"]
    if (
        datetime.fromisoformat(started).tzinfo != UTC
        or set(rows) != set().union(*GROUPS.values())
        or report["id"] != fingerprint({k: v for k, v in report.items() if k != "id"})
    ):
        raise ValueError("Study is incomplete or changed")
    for term, row in rows.items():
        ns = row["ns"]
        if (
            not isinstance(ns, list)
            or len(ns) != 2
            or any(
                not isinstance(pair, list)
                or len(pair) != 2
                or any(type(n) is not int or n <= 0 for n in pair)
                for pair in ns
            )
        ):
            raise ValueError("Missing paired time")
        held = set(row["held"])
        if held != expected_holds(term) or row["held"] != sorted(held):
            raise ValueError("Invalid public article set")
        incident = min(held, key=lambda k: fingerprint(["incident", k]), default=None)
        paths = (
            {m: session(m, incident, held.__contains__) for m in METHODS}
            if incident
            else {}
        )
        expected = {
            "ns": ns,
            "held": sorted(held),
            "incident": incident,
            "paths": paths,
        }
        if fingerprint(row) != fingerprint(expected):
            raise ValueError("Invalid incident or follow-up decision")
    if assemble(rows, started)["id"] != report["id"]:
        raise ValueError("Reference data, method or scores differ")
    if replay and collect()["outcomes"] != report["outcomes"]:
        raise ValueError("The current SDK did not reproduce the decisions")
    return report["outcomes"]


@lru_cache(maxsize=2)
def _display(serialized, archived):
    report = json.loads(serialized)
    verify(report, replay=False)
    return {
        "archived": archived,
        "report": report,
        "groups": GROUPS,
        "names": {k: book.BOOK[k]["title"] for k in book.KEYS},
    }


def display(history):
    try:
        if history:
            return _display(json.dumps(history[0]["data"], sort_keys=True), False)
        archive = (
            Path(__file__).resolve().parents[3]
            / "docs/evidence-defence/public-holds.json"
        )
        return _display(archive.read_text(encoding="utf-8"), True)
    except (
        OSError,
        KeyError,
        IndexError,
        AttributeError,
        TypeError,
        ValueError,
        OverflowError,
    ):
        return {"unavailable": True}
