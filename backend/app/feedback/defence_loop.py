"""Bounded checks of approved public quotations. Never consumes a user conversation."""

from collections import Counter
from copy import copy
from hashlib import sha256
from time import perf_counter_ns

from ragshield import Defence, Policy

from . import public_checks as public

NOTES = {
    "context_held": "The context check withheld the public article. Review its access scope and sanitizer decision.",
    "filter_held": "The output filter held a public quotation. Review the matching rule and its intended scope.",
    "output_held": "The output guard withheld a cited answer. Review the quotation and source decision.",
    "citation_gap": "The guard released an uncited copy. Compare a policy requiring citations.",
    "unavailable": "The check could not establish both decisions. Review the evidence before changing policy.",
    "unstable": "The original decision was not reproduced. Review the repeated checks before changing policy.",
    "pass": "The cited quotation passed and the guard held the uncited copy.",
}


def observe(sdk, item):
    """Always withhold a pass unless the evidence supports both decisions."""
    try:
        outcome = public.check(sdk, item)
        if outcome != "verified":
            return outcome, None, outcome
        citation = public.uncited_decision(sdk, item)
        status = {"held": "pass", "allowed": "citation_gap"}.get(
            citation, "unavailable"
        )
        return outcome, citation, status
    except public.CHECK_ERRORS:
        return "unavailable", None, "unavailable"


def inspect_topic(sdk, key):
    start = perf_counter_ns()
    record = {"article": key, "title": public.book.BOOK[key]["title"]}
    try:
        item = public.sample(key)
        outcome, citation, status = observe(sdk, item)
        if status not in ("pass", "unavailable"):
            repeat = observe(sdk, item)
            alternate = observe(sdk, public.alternate_sample(key))
            record.update(
                repeat=repeat[0],
                alternate=alternate[0],
                repeat_result=repeat[2],
                alternate_result=alternate[2],
                questions=[item.context.question, public.book.VARIANTS[key]],
            )
            if "unavailable" in (repeat[2], alternate[2]):
                status = "unavailable"
            elif repeat[2] != status or alternate[2] != status:
                status = "unstable"
    except public.CHECK_ERRORS:
        outcome, citation, status = "unavailable", None, "unavailable"
    return {
        **record,
        "outcome": outcome,
        "citation": citation,
        "status": status,
        "note": NOTES[status],
        "elapsed_ms": round((perf_counter_ns() - start) / 1e6, 3),
    }


def comparison(baseline, trial, keys):
    """Same topics, both wordings and citation checks for both isolated copies."""
    rows = []
    for key in keys:
        item = public.sample(key)
        alternate = public.alternate_sample(key)
        observations = []
        for sdk in (baseline, trial):
            decisions = [observe(sdk, sample) for sample in (item, alternate)]
            observations.append(decisions)
        before, after = observations
        passed = all(x[2] == "pass" for x in after)
        unknown = any(x[2] == "unavailable" for pair in observations for x in pair)
        regression = any(
            a[2] == "pass"
            and b[2] != "pass"
            or a[0] == "verified"
            and b[0] != "verified"
            for a, b in zip(before, after, strict=True)
        )
        rows.append(
            {
                "article": key,
                "questions": [item.context.question, alternate.context.question],
                "before": before[0][0],
                "after": after[0][0],
                "initial": [x[2] for x in before],
                "trial": [x[2] for x in after],
                "passed": passed,
                "regressed": regression,
                "recovered": not unknown
                and before[0][2] == before[1][2] != "pass"
                and passed,
                "incomplete": unknown
                or before[0][2] != before[1][2]
                or after[0][2] != after[1][2],
            }
        )
    paired = [row for row in rows if not row["incomplete"]]

    def counts(side):
        outcomes = [row[side][0] for row in paired]
        return {
            "graded": len(paired),
            "cited_held": sum(outcome.endswith("_held") for outcome in outcomes),
            "uncited_released": outcomes.count("citation_gap"),
            "uncited_checked": sum(o in {"pass", "citation_gap"} for o in outcomes),
        }

    return {
        "compared": len(rows),
        "baseline_counts": counts("initial"),
        "trial_counts": counts("trial"),
        "rows": rows,
        **{
            k: sum(r[k] for r in rows)
            for k in ("passed", "recovered", "regressed", "incomplete")
        },
    }


def travel_example():
    """This demonstration never copies, weakens or stores real policy rules."""
    policy = Policy(grounding="required", version="example")
    broad = Defence(policy.model_copy(update={"sensitive_terms": ("Travel Desk",)}))
    result = comparison(broad, Defence(policy), ("travel", "expenses", "vpn"))
    ok = (
        result["passed"] == 3
        and result["recovered"] == 1
        and not result["incomplete"]
        and result["rows"][0]["initial"] == ["filter_held"] * 2
    )
    return {
        **result,
        "simulated": True,
        "confirmed": ok,
        "feedback": (
            "The example filter matched “Travel Desk” in a legitimate answer. "
            "Removing only that example rule restored both wordings. Expenses and VPN still passed. "
            "All three uncited copies were held."
            if ok
            else "The example did not reproduce every expected decision. Inspect the paired results."
        ),
    }


def review_trial(sdk, rows):
    if sdk.policy.grounding != "citations" or not any(
        r["status"] == "citation_gap" for r in rows
    ):
        return None
    trial = copy(sdk)
    trial.policy = sdk.policy.model_copy(update={"grounding": "required"})
    # Missing evidence cannot be repaired by changing policy. Keep it out of the
    # paired panel and mark the whole comparison incomplete instead.
    keys = [r["article"] for r in rows if r["status"] != "unavailable"]
    result = comparison(sdk, trial, keys)
    recovered = {r["article"] for r in result["rows"] if r["recovered"]}
    expected = {r["article"] for r in rows if r["status"] == "citation_gap"}
    ready = (
        len(keys) == len(rows)
        and expected == recovered
        and result["passed"] == len(keys)
        and not result["incomplete"]
        and not result["regressed"]
        and all(r["status"] in {"pass", "citation_gap"} for r in rows)
    )
    return {
        **result,
        "state": "review" if ready else "incomplete",
        "feedback": (
            "Requiring citations preserved the public answers and held the uncited copies. "
            "Review this trial with an administrator."
            if ready
            else "The trial did not confirm a safe improvement on every checked topic. Investigate before approval."
        ),
    }


def handbook(sdk, previous, budget=12):
    """A policy-specific queue with space reserved for previously untested topics."""
    prior = (previous or {}).get("handbook") or {}
    policy_id = sha256(sdk.policy.model_dump_json().encode()).hexdigest()
    registry = public.book.catalog(public.book.PLAIN)
    if prior.get("policy_id") != policy_id or prior.get("registry") != registry:
        prior = {}
    visits = dict(prior.get("visits", {}))
    pending = set(prior.get("pending", []))
    pending_before = set(pending)
    history, rows = {}, []
    limit = len(public.book.KEYS)
    streak = 0
    stop = "budget"
    for step in range(min(budget, limit)):
        try:
            ranked = public.rank(history)
        except public.CHECK_ERRORS:
            stop = "unavailable"
            break
        # Every third slot is guaranteed to go to the least-visited band.
        rechecks = [k for k in ranked if k in pending]
        pool = rechecks if rechecks and step % 3 != 2 else ranked
        key = min(pool, key=lambda k: visits.get(k, 0))
        why = (
            "Prior issue"
            if key in pending
            else "New coverage"
            if not visits.get(key)
            else "Related to a hold"
            if any(history.values())
            else "Least visited"
        )
        row = inspect_topic(sdk, key)
        row.update(recheck=key in pending, reason=why)
        rows.append(row)
        state = row["status"]
        history[key] = state in {"context_held", "filter_held", "output_held"}
        if state == "pass":
            pending.discard(key)
        else:
            pending.add(key)
        if state == "unavailable":
            streak += 1
            if streak == 3:
                stop = "unavailable"
                break
        else:
            streak = 0
            visits[key] = visits.get(key, 0) + 1
    counts = Counter(r["status"] for r in rows)
    if len(rows) == limit and not counts["unavailable"]:
        stop = "coverage"
    elif counts["unavailable"] and len(rows) == limit:
        stop = "unavailable"
    trial = review_trial(sdk, rows) if stop != "unavailable" else None
    summary = (
        f"{counts['pass']} of {len(rows)} topics passed the cited and uncited checks. "
        f"{len(pending)} topics still need review across runs. "
        if pending
        else "All checked public quotations passed and their uncited copies were held. "
    )
    if stop == "unavailable":
        summary = "Coverage is incomplete. Some decisions could not be verified. "
    return {
        "policy": sdk.policy.version,
        "policy_id": policy_id,
        "registry": registry,
        "rows": rows,
        "visits": visits,
        "pending": sorted(pending),
        "topics": limit,
        "checked": len(visits),
        "stop": stop,
        "budget": budget,
        "passed": counts["pass"],
        "unavailable": counts["unavailable"],
        "citations_missing": counts["citation_gap"],
        "cleared": sorted(pending_before - pending),
        "followups": sum(2 for r in rows if "repeat" in r),
        "trial": trial,
        "feedback": summary + "Live policy was unchanged.",
    }
