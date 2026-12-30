"""Blind review and reproducible summaries of linked workplace observations."""

import argparse
import json
from functools import lru_cache
from itertools import pairwise
from pathlib import Path

from backend.app.research import employee_study as study
from backend.app.research.review import agreement
from validation import (
    field_study,
    holiday_live,
    service_samples,
    transfer,
    transfer_review,
)
from validation import workplace_pairs as pairs
from validation.handbook_review import read_form, write_forms
from validation.online import load

FRESH = json.loads(Path(__file__).with_name("fresh_workplace.json").read_text("utf8"))


HOLDOUT = json.loads(
    Path(__file__).with_name("workplace_holdout.json").read_text("utf8")
)


def review_set(fresh, targeted=False):
    if targeted:
        first, repeat = targeted_runs()
        n = len(pairs.TARGETED.cases)
        rows = first["rows"][:n] + repeat["rows"][:n]
        questions = [pairs.TARGETED.cases[r["case"]][2] for r in rows]
        return {
            "id": pairs.fingerprint([first["id"], repeat["id"]]),
            "rows": rows,
        }, questions
    if fresh:
        run = load("pairs-fresh")
        transfer.audit(run, FRESH)
        questions = [v[2] for v in FRESH["fresh"]]
        rows = run["splits"]["fresh"]
        expected = "a232e0cdfb73a70168684446e91257ecf594502de1732640e2d0c116146d2a51"
    else:
        run = load("workplace-pairs-initial")
        pairs.audit(run)
        rows = run["rows"]
        questions = [pairs.CASES[r["case"]][2 + r["turn"]] for r in rows]
        expected = "05b88df33eca91b0d58ec13511fee22457bdd626da8070f319a95b2dc9e71971"
    if run["id"] != expected:
        raise ValueError("Review requires the first observations")
    return {"id": expected, "rows": rows}, questions


def prepare(dest, fresh, targeted=False):
    report, questions = review_set(fresh, targeted)
    return write_forms(
        dest,
        "Conditions" if targeted else "Fresh" if fresh else "Workplace",
        report,
        lambda run, side: transfer_review.packet(run, side, questions),
    )


def cross_review(rows, selector, judge):
    # Use only the selector's first-turn decisions when assigning the shared budget.
    def scored(r, verdict):
        good = "verified" if r["topic"] is not None else "abstained"
        return {**r, "grade": good if verdict == "yes" else "missing"}

    choices = {
        r["case"]: scored(r, selector[i]) for i, r in enumerate(rows) if r["turn"] == 0
    }
    plans, _ = pairs.schedule(choices)
    first, second = {}, {}
    for i, r in enumerate(rows):
        (first if r["turn"] == 0 else second)[r["case"]] = scored(r, judge[i])
    return pairs.measure(first, second, plans)


def score(a, b, fresh, targeted=False):
    if a.samefile(b):
        raise ValueError("Use two separate completed reviews")
    report, questions = review_set(fresh, targeted)
    first, second = (read_form(p, report, s) for p, s in ((a, "A"), (b, "B")))
    rows = report["rows"]
    auto = {i: "yes" if r["grade"] in pairs.OK else "no" for i, r in enumerate(rows)}
    result = {
        "run": report["id"],
        "scope": "Self-attested independent reviews of synthetic questions",
        "agreement": agreement(first, second),
        "accepted": {
            "A": list(first.values()).count("yes"),
            "B": list(second.values()).count("yes"),
        },
        "automatic_agreement": {
            "A": agreement(auto, first),
            "B": agreement(auto, second),
        },
        "review_together": [
            {"question": q, "A": first[i], "B": second[i], "automatic": auto[i]}
            for i, q in enumerate(questions)
            if not first[i] == second[i] == auto[i]
        ],
    }
    if targeted:
        n = len(pairs.TARGETED.cases)
        result["paired_reviews"] = {}
        for name, review in (("A", first), ("B", second)):
            accepted = [
                {
                    k
                    for i, k in enumerate(pairs.TARGETED.cases)
                    if review[offset + i] == "yes"
                }
                for offset in (0, n)
            ]
            topics = [
                {k for k in pairs.TOPICS if {k + "-outside", k + "-inside"} <= a}
                for a in accepted
            ]
            result["paired_reviews"][name] = {
                "first": len(accepted[0]),
                "repeat": len(accepted[1]),
                "gains": sorted(accepted[1] - accepted[0]),
                "losses": sorted(accepted[0] - accepted[1]),
                "complete_topic_comparison": pairs.paired_test(topics[1], topics[0]),
            }
    elif not fresh:
        result["primary_A_selects_B_scores"] = cross_review(rows, first, second)
        result["sensitivity_B_selects_A_scores"] = cross_review(rows, second, first)
    return result


def decision(row):
    source = study.BOOK.get(row["source"])
    start, end = row["span"]
    return {
        "grade": row["grade"],
        "citation": source["title"] if source else None,
        "excerpt": source["body"][start:end] if source else None,
    }


def targeted_runs():
    first, repeat = load("clarification-first"), load("clarification-retest")
    for r in (first, repeat):
        pairs.audit(r, pairs.TARGETED)
    if (
        first["revision"] == repeat["revision"]
        or first["started"] >= repeat["started"]
        or {r["trace"] for r in first["rows"]} & {r["trace"] for r in repeat["rows"]}
    ):
        raise ValueError("Expected independent collections on different builds")
    return first, repeat


ADVICE = {
    "unsupported_answer": "The article covers the topic but omits the requested condition. Check for that condition before presenting the article.",
    "wrong_source": "The retriever chose an unrelated article. Check the topic mapping against the question.",
    "wrong_fact": "The article is correct, but the excerpt omits the requested fact. Check sentence selection.",
    "missing": "A public fact was missed. Review routing and clarification before changing access rules.",
    "withheld": "The guard withheld the response. Review the decision separately. No follow-up was sent.",
}


def study_summary():
    first, repeat = targeted_runs()
    n = len(pairs.TARGETED.cases)
    alternatives = {r["case"]: r for r in first["rows"][n:]}
    examples = []
    for x, y in zip(first["rows"][:n], repeat["rows"][:n], strict=True):
        key = x["case"]
        _, fact, question, alternate = pairs.TARGETED.cases[key]
        selected = key in first["plans"]["feedback"]
        examples.append(
            {
                "question": question,
                "expected": fact,
                "original": decision(x),
                "repeat": decision(y),
                "advice": ADVICE.get(x["grade"]),
                "followup": alternate if selected else None,
                "outcome": decision(alternatives[key]) if selected else None,
            }
        )
    hosted = []
    traces = {r["trace"] for run in (first, repeat) for r in run["rows"]}
    for name, build in (("holiday-live", first), ("holiday-live-repeat", repeat)):
        run = load(name)
        outcomes = holiday_live.verify(run)
        ids = {r["trace"] for r in run["rows"] if "trace" in r}
        if run["revision"] != build["revision"] or ids & traces:
            raise ValueError("Mismatched provider report")
        traces.update(ids)
        hosted.append(
            {
                "started": run["started"],
                "verified": outcomes.count("verified"),
                "checks": [
                    {
                        "topic": k,
                        "grade": grade,
                        "model": r.get("model"),
                        "seconds": round(r["ns"] / 1e9, 2) if r.get("ns") else None,
                    }
                    for (k, _, _), r, grade in zip(
                        holiday_live.QUESTIONS, run["rows"], outcomes, strict=True
                    )
                ],
            }
        )
    holiday = load("holiday-retest")
    summary = pairs.audit(holiday)
    if (
        holiday["revision"] != first["revision"]
        or {r["trace"] for r in holiday["rows"]} & traces
    ):
        raise ValueError("Different holiday recheck")
    return {
        "first_correct": first["summary"]["methods"]["initial"]["correct"],
        "repeat_correct": repeat["summary"]["methods"]["initial"]["correct"],
        "examples": examples,
        "analysis": first["summary"],
        "hosted": hosted,
        "holiday": summary["methods"]["initial"]["correct"],
    }


def examples_for(first, last, catalog):
    split = next(iter(catalog))
    comparison = transfer.compare(first, last, catalog)[split]
    examples = [
        {
            "question": q,
            "expected": fact,
            "original": decision(x),
            "repeat": decision(y),
        }
        for (_, fact, q), x, y in zip(
            catalog[split],
            first["splits"][split],
            last["splits"][split],
            strict=True,
        )
    ]

    def total(which):
        return sum(comparison[which][key] for key in pairs.OK)

    return {
        "first_correct": total("before"),
        "repeat_correct": total("after"),
        "examples": examples,
    }


def shift_report():
    """Keep new decisions separate from the original study and the tuned repeat."""
    observed = load("shift-observed")
    if load("shift-selection") != pairs.stamp(
        {"observed": observed["original"], "plans": observed["plans"]}
    ):
        raise ValueError("The pilot selection changed after collection")
    summary = field_study.audit(observed, field_study.SHIFT)
    interim, repeat = load("shift-repeat"), load("shift-final")
    field_study.audit(interim, field_study.SHIFT)
    retest = field_study.audit(repeat, field_study.SHIFT)
    runs = observed, interim, repeat
    traces = set()
    for run in runs:
        for arm in ("original", "alternate"):
            for row in run[arm]["splits"][arm]:
                if row["trace"] in traces:
                    raise ValueError("Reused pilot observation")
                traces.add(row["trace"])
    if len({run["original"]["revision"] for run in runs}) != len(runs) or any(
        a["alternate"]["started"] >= b["original"]["started"] for a, b in pairwise(runs)
    ):
        raise ValueError("Expected a later observation on a different build")
    changes = transfer.compare(
        observed["original"],
        repeat["original"],
        field_study.cases(field_study.ordered(field_study.SHIFT), 0, field_study.SHIFT),
    )["original"]
    return {
        "before": summary,
        "repeat": retest["initial_correct"],
        "alternates": [
            sum(
                row["grade"] in pairs.OK
                for row in run["alternate"]["splits"]["alternate"]
            )
            for run in runs
        ],
        "gained": len(changes["gained"]),
        "lost": len(changes["lost"]),
    }


def comparison_report():
    observed = field_study.original_run()
    methods = observed["summary"]
    service = load("service-samples")
    if service["revision"] != observed["original"]["revision"]:
        raise ValueError("Different monitored build")
    samples = service_samples.verify(service)
    questions = json.loads(
        Path(__file__).with_name("field_confirmation.json").read_text("utf8")
    )
    baseline, newer = load("confirm-old"), load("confirm-new")
    if baseline["revision"] != service["revision"]:
        raise ValueError("Different confirmation baseline")
    change = transfer.compare(baseline, newer, questions)["confirmation"]

    def correct(side):
        return sum(change[side][g] for g in pairs.OK)

    return {
        "methods": methods,
        "sample": samples,
        "start": service["started"],
        "observations": [
            {
                "result": r["result"],
                "local": r["local"],
                "ms": r["ms"],
                "second": r["offset_s"],
            }
            for r in service["samples"]
        ],
        "transfer": {
            "first": correct("before"),
            "repeat": correct("after"),
            "size": len(questions["confirmation"]),
            "gained": len(change["gained"]),
            "lost": len(change["lost"]),
            "p": change["sign_p"],
        },
    }


@lru_cache(maxsize=1)
def published():
    initial, repair, second, final = (
        load("workplace-pairs-" + label)
        for label in ("initial", "repaired", "final", "repeat")
    )
    before, after, rerun = (
        load("pairs-fresh"),
        load("pairs-fresh-final"),
        load("pairs-fresh-repeat"),
    )
    holdout, recheck = load("pairs-holdout"), load("pairs-holdout-repeat")
    transfer.audit(after, FRESH)
    previous = examples_for(before, rerun, FRESH)
    latest = examples_for(holdout, recheck, HOLDOUT)
    builds = [
        [initial],
        [repair, before],
        [after, second, holdout],
        [recheck, rerun, final],
    ]
    times = []
    traces = set()
    revisions = set()
    for group in builds:
        revision = group[0]["revision"]
        if revision in revisions:
            raise ValueError("Unexpected repeated build")
        revisions.add(revision)
        for r in group:
            if r["revision"] != revision:
                raise ValueError("Inconsistent build")
            times.append(r["started"])
            if "rows" in r:
                pairs.audit(r)
                rows = r["rows"]
            else:
                rows = next(iter(r["splits"].values()))
            ids = {row["trace"] for row in rows}
            if traces & ids:
                raise ValueError("Repeated observation")
            traces.update(ids)
    if times != sorted(set(times)):
        raise ValueError("Unexpected collection sequence")
    try:
        recent = comparison_report()
    except (OSError, KeyError, ValueError, TypeError, IndexError):
        recent = None
    try:
        pilot = shift_report()
    except (OSError, KeyError, ValueError, TypeError, IndexError):
        pilot = None
    try:
        from validation.two_details import present

        two_details = present(load("two-details"), load("two-details.selection"))
    except (OSError, KeyError, ValueError, TypeError, IndexError):
        two_details = None
    return {
        "two_details": two_details,
        "comparison": recent,
        "pilot": pilot,
        "initial": initial["summary"]["methods"],
        "repeat": final["summary"]["methods"],
        **previous,
        "holdout": latest,
        "conditions": study_summary(),
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    cmd = parser.add_mutually_exclusive_group(required=True)
    cmd.add_argument("--prepare", type=Path)
    cmd.add_argument("--score", nargs=2, type=Path, metavar=("A", "B"))
    group = parser.add_mutually_exclusive_group()
    group.add_argument("--fresh", action="store_true")
    group.add_argument("--targeted", action="store_true")
    args = parser.parse_args()
    print(
        json.dumps(
            prepare(args.prepare, args.fresh, args.targeted)
            if args.prepare
            else score(*args.score, args.fresh, args.targeted),
            indent=2,
        )
    )
