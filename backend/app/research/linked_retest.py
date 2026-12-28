"""Paired, scoped Northstar re-tests with two independent local requests per pair."""

import asyncio
import re
from datetime import UTC, datetime
from statistics import median
from time import perf_counter_ns

from ragshield import Defence, Policy

from . import autonomous, guard_transfer, paired, strict_recovery
from .answer_study import OK, PRIORITY, fingerprint, observe_public
from .guard_review import verdict

ORIGINAL = "linked-retest-v1"
EXTENDED = "linked-retest-v2"
VERSION = "linked-retest-v3"
BASE = Policy(version="v2", grounding="required")
TRIAL = BASE.model_copy(
    update={"grounding": "extractive", "version": "trial-extractive-v1"}
)
ARMS = {"active": BASE, "trial": TRIAL}
TOPICS = paired.KEYS
BUDGET = 8
METHODS = ("feedback", "rank", "fixed")
PAIR_LIMIT = 45
MAX_CALLS = 2 * len(ARMS) * PAIR_LIMIT


def calibration():
    # Only the benign handbook quotes and their local verification controls
    # enter this step. Never transmit the edited drafts.
    cases = [(k, drafts) for k, drafts in guard_transfer.examples() if k not in TOPICS]
    scores = {}
    for arm, policy in ARMS.items():
        sdk = Defence(policy)
        scores[arm] = {
            label: [k for k, row in cases if verdict(sdk, row[label])]
            for label in ("quote", "paraphrase", "changed_value")
        }
    return {"articles": [k for k, _ in cases], "allowed": scores}


def schedule(history, *, diagnostic=True):
    """Yield only the next missing pair. Read no trial grades or future slots."""
    plans = {method: [] for method in METHODS}
    for topic in TOPICS:
        yield topic, 0, "initial"
    for method in METHODS:
        plan = plans[method]
        # Each scheduler sees its own prefix plus the common initial observations.
        seen = {k: [history[k, 0]["active"]] for k in TOPICS}
        while len(plan) < BUDGET:
            if method == "feedback":
                choice = autonomous.choose(seen, TOPICS)
                if choice is None:
                    break
                key, step, reason = choice
            elif method == "rank":
                misses = [
                    (len(rows), k)
                    for k, rows in seen.items()
                    if len(rows) < 3 and not rows[-1]["top_hit"]
                ]
                if not misses:
                    break
                step, key = min(misses)
                reason = "rank_miss"
            else:
                key, step, reason = TOPICS[len(plan)], 1, "fixed"
            if (key, step) not in history:
                yield key, step, reason
            plan.append({"topic": key, "step": step, "reason": reason})
            seen[key].append(history[key, step]["active"])
    if diagnostic:
        # Freeze all primary plans first. Never let extra calls influence a comparison.
        extra = plans["diagnostic"] = []
        last = {item["topic"]: item["step"] for item in plans["feedback"]}
        for key in TOPICS:
            step = last.get(key, 0)
            if step == 2 or history[key, step]["active"]["grade"] in (OK, "withheld"):
                continue
            if len(extra) >= 4:
                break
            if (key, 2) not in history:
                if len(history) >= PAIR_LIMIT:
                    break
                yield key, 2, "diagnostic"
            extra.append({"topic": key, "step": 2, "reason": "diagnostic"})
    return plans


def order(index, reverse):
    return list(ARMS)[::-1] if (index + reverse) % 2 else list(ARMS)


def outcome(history, plan, arm):
    last = {item["topic"]: item["step"] for item in plan}
    initial = {k for k in TOPICS if history[k, 0][arm]["grade"] == OK}
    grades = {k: history[k, last.get(k, 0)][arm]["grade"] for k in TOPICS}
    final = {k for k in TOPICS if grades[k] == OK}
    return {
        "verified": sorted(final),
        "recovered": sorted(final - initial),
        "lost": sorted(initial - final),
        "unresolved": {k: grade for k, grade in grades.items() if grade != OK},
    }


def summary(history, plans):
    results = {}
    for method, plan in {
        "initial": [],
        **{name: plans[name] for name in METHODS},
    }.items():
        entry = {arm: outcome(history, plan, arm) for arm in ARMS}
        a, b = (set(entry[arm]["verified"]) for arm in ARMS)
        results[method] = {
            **entry,
            "plan": plan,
            "trial_losses": sorted(a - b),
            "trial_gains": sorted(b - a),
        }
    contrasts = {}
    for method in ("fixed", "rank"):
        test = paired.paired_test(
            set(results["feedback"]["active"]["verified"]),
            set(results[method]["active"]["verified"]),
        )
        p = test["sign_p"]
        contrasts[method] = {**test, "adjusted_p": None if p is None else min(1, 2 * p)}
    delta = [pair["trial"]["ns"] - pair["active"]["ns"] for pair in history.values()]
    timing = {
        arm: round(median(row[arm]["ns"] for row in history.values()) / 1e6, 3)
        for arm in ARMS
    }
    timing["paired_delta"] = round(median(delta) / 1e6, 3)
    extra = plans.get("diagnostic", [])
    extension = {}
    if "diagnostic" in plans:
        extension["diagnostic"] = {
            "plan": extra,
            "extra_calls": 2
            * sum(pair["reason"] == "diagnostic" for pair in history.values()),
            **{arm: outcome(history, plans["feedback"] + extra, arm) for arm in ARMS},
        }
    return {
        **extension,
        "results": results,
        "contrasts": contrasts,
        "median_ms": timing,
        "new_holds": [
            [k, step]
            for (k, step), pair in history.items()
            if pair["active"]["grade"] == OK and pair["trial"]["grade"] == "withheld"
        ],
        "different_grades": sum(
            pair["active"]["grade"] != pair["trial"]["grade"]
            for pair in history.values()
        ),
    }


def replay(rows, reverse, traces, diagnostic):
    history = {}
    choices = schedule(history, diagnostic=diagnostic)
    for index, pair in enumerate(rows):
        choice = next(choices, None)
        if choice is None:
            raise ValueError("Unexpected extra request")
        k, step, _why = choice
        arms = order(index, reverse)
        if set(pair) != {"topic", "step", "reason", "order", *ARMS} or (
            (pair["topic"], pair["step"], pair["reason"]) != choice
            or type(pair["step"]) is not int
            or pair["order"] != arms
        ):
            raise ValueError("Incorrect paired schedule")
        for arm in arms:
            item = pair[arm]
            if (
                set(item) != {"trace", "grade", "top_hit", "step", "version", "ns"}
                or item["version"] != ARMS[arm].version
                or type(item["step"]) is not int
                or item["step"] != step
                or item["grade"] not in (*PRIORITY, OK)
                or type(item["top_hit"]) is not bool
                or type(item["ns"]) is not int
                or item["ns"] <= 0
                or not re.fullmatch(r"[0-9a-f]{32}", item["trace"])
                or item["trace"] in traces
            ):
                raise ValueError("Invalid paired guard observation")
            traces.add(item["trace"])
        history[k, step] = pair
    try:
        next(choices)
    except StopIteration as done:
        return summary(history, done.value)
    raise ValueError("Missing paired observations")


def assemble(rounds, started, engine, revision, version=VERSION):
    if (
        version not in (VERSION, EXTENDED, ORIGINAL)
        or len(rounds) != 2
        or engine not in ("MiniLM", "LSA")
        or not re.fullmatch(r"[0-9a-f]{32}", revision)
        or datetime.fromisoformat(started).tzinfo is None
    ):
        raise ValueError("Incomplete linked comparison")
    calibration_result = calibration()
    allowed = calibration_result["allowed"]
    if not allowed["active"]["changed_value"]:
        raise ValueError("No evidence for an extractive trial")
    traces = set()
    summaries = [
        replay(rows, i, traces, version != ORIGINAL) for i, rows in enumerate(rounds)
    ]

    def decisions(rows):
        return [
            (
                r["topic"],
                r["step"],
                r["reason"],
                *[(r[a]["grade"], r[a]["top_hit"]) for a in ARMS],
            )
            for r in rows
        ]

    stable = decisions(rounds[0]) == decisions(rounds[1])
    lost = sorted(
        set(allowed["active"]["paraphrase"]) - set(allowed["trial"]["paraphrase"])
    )
    recovery = (
        strict_recovery.review(TRIAL, lost) if version == VERSION and lost else None
    )
    if not stable:
        advice = "Repeat the review. The observed decisions changed between rounds."
    elif recovery and any(
        r["counts"]["invalid_released"] or r["counts"]["held"]
        for r in recovery.values()
    ):
        advice = "Keep the current policy. The local recovery check still shows errors."
    elif recovery and not any(s["new_holds"] for s in summaries):
        advice = "Keep the current policy. Checked quotes resolved the local holds. Review the replacements before considering a policy change."
    elif lost or any(s["new_holds"] for s in summaries):
        advice = "Keep the current policy. Strict quotation matching withheld valid content. Review the affected examples before changing the guard."
    else:
        advice = (
            "No new holds observed. Review the evidence before considering a change."
        )
    return autonomous.stamp(
        {
            "version": version,
            "started": started,
            "engine": engine,
            "revision": revision,
            "policies": {k: p.model_dump(mode="json") for k, p in ARMS.items()},
            "catalog": fingerprint([TOPICS, guard_transfer.TOPICS]),
            "calibration": calibration_result,
            "lost_paraphrases": lost,
            **({"recovery": recovery} if recovery else {}),
            "attempts": len(traces),
            "budget": BUDGET,
            "topics": len(TOPICS),
            "rounds": rounds,
            "summaries": summaries,
            "repeatable": stable,
            "advice": advice,
        }
    )


def audit(report):
    expected = assemble(
        report["rounds"],
        report["started"],
        report["engine"],
        report["revision"],
        report["version"],
    )
    if fingerprint(report) != fingerprint(expected):
        raise ValueError("Modified linked re-test")


async def run(link, policy, progress):
    if policy != BASE or not calibration()["allowed"]["active"]["changed_value"]:
        raise ValueError(
            "Requires the original public v2 policy and a calibration finding"
        )
    meta = await link.describe()
    started = datetime.now(UTC).isoformat()
    rounds = []
    progress.update(planned=MAX_CALLS, completed=0)
    async with asyncio.timeout(240), link.client() as client:
        for reverse in range(2):
            if reverse:
                # Local study traffic is capped at 90 requests in a rolling minute.
                progress.update(waiting=True)
                await asyncio.sleep(61)
                progress.update(waiting=False)
            history = {}
            for key, step, why in schedule(history):
                arms = order(len(history), reverse)
                pair = {"topic": key, "step": step, "reason": why, "order": arms}
                for arm in arms:
                    progress.update(topic=key, arm=arm, round=reverse + 1)
                    start = perf_counter_ns()
                    grade, top, trace = await observe_public(
                        link, client, ARMS[arm], "fresh", meta["revision"], key, step
                    )
                    pair[arm] = {
                        "ns": perf_counter_ns() - start,
                        "trace": trace,
                        "step": step,
                        "grade": grade,
                        "top_hit": top,
                        "version": ARMS[arm].version,
                    }
                    if type(top) is not bool:
                        raise ValueError("Missing rank")
                    progress["completed"] += 1
                history[key, step] = pair
            rounds.append(list(history.values()))
    return assemble(rounds, started, meta["engine"], meta["revision"])
