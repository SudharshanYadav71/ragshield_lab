"""Local public-answer controls. Nothing from an employee's request is replayed."""

import re
from collections import Counter
from copy import copy
from dataclasses import dataclass, replace
from functools import lru_cache

from ragshield import Context, Draft

from ..handbook_guard import ChatEvidence, approved, validate_envelope
from ..research import employee_study as book
from ..research.layer_review import IDENTITY
from . import hold_ranking

ANCHORS = {
    "payroll": "pay_help",
    "personal": "time_help",
    "employee_record": "reviews",
    "restricted": "access",
    "ordinary": "leave",
    "benefit_gap": "wellbeing",
}


@dataclass(frozen=True)
class Sample:
    context: Context
    quote: Draft
    count: int


@lru_cache(maxsize=51)
def sample(key):
    doc = book.document(key)
    if not approved(doc):
        raise ValueError("Unverified public sample")
    return Sample(
        Context(**IDENTITY, question=book.BOOK[key]["question"], documents=[doc]),
        Draft(**IDENTITY, sources=[doc], text=doc.text, cited_ids=[key]),
        len(re.split(r"(?<=[.!?])\s+", doc.text.strip())),
    )


def alternate_sample(key):
    """Keep the source, quote and identity fixed. Only the approved wording changes."""
    item = sample(key)
    ctx = item.context.model_copy(update={"question": book.VARIANTS[key]})
    return replace(item, context=ctx)


def check(sdk, item):
    """Use private receipts, never the live evidence ledger or an external service."""
    ledger = ChatEvidence()
    policy = sdk.policy
    ctx = item.context
    result = validate_envelope(ctx, sdk.build_context(ctx), sdk)
    evidence = ledger.check("build_context", ctx, result, policy, "ordinary", "public")
    key = item.quote.cited_ids[0]
    if evidence["action"] != "ALLOW" or [x["id"] for x in evidence["documents"]] != [
        key
    ]:
        return "context_held"
    decision = ledger.check(
        "inspect_response",
        item.quote,
        sdk.inspect_response(item.quote, evidence["trace_id"]),
        policy,
        "ordinary",
        "public",
    )
    if decision["action"] != "ALLOW":
        return (
            "filter_held"
            if decision.get("reason") == "sensitive_match"
            else "output_held"
        )
    if decision.get("citation_range") != {
        "article": key,
        "first": 1,
        "last": item.count,
    }:
        raise ValueError("Incomplete public quotation proof")
    return "verified"


@lru_cache(maxsize=1)
def vocabulary():
    words = {
        key: sorted(set(re.findall("[a-z]{4,}", sample(key).quote.text.lower())))
        for key in book.KEYS
    }
    counts = Counter(w for tokens in words.values() for w in tokens)
    return words, counts


def rank(history):
    """Only consumes the synthetic public IDs and observed hold/pass flags."""
    words, counts = vocabulary()
    held = [k for k, value in history.items() if value]
    kept = [k for k, value in history.items() if not value]
    pos = Counter(w for k in held for w in words[k])
    neg = Counter(w for k in kept for w in words[k])

    def score(key):
        return sum(
            (pos[w] / max(1, len(held)) - neg[w] / max(1, len(kept))) / counts[w]
            for w in words[key]
        )

    return sorted((k for k in book.KEYS if k not in history), key=score, reverse=True)


@lru_cache(maxsize=1)
def filter_catalog():
    return {k: hold_ranking.features(sample(k).quote.text) for k in book.KEYS}


def uncited_decision(sdk, item):
    """Inspect an isolated copy of a public quotation without a citation."""
    draft = item.quote.model_copy(update={"cited_ids": ()})
    decision = sdk.inspect_response(draft)
    if decision["text"] is None and decision.get("reason") == "missing_citation":
        return "held"
    if decision["action"] == "ALLOW" and decision["text"] == draft.text:
        return "allowed"
    return "inconclusive"


def citation_review(sdk, item):
    """Pair a verified public quotation with a local SDK-only copy lacking its citation."""
    before = uncited_decision(sdk, item)
    if before == "held":
        return {
            "outcome": before,
            "note": "The SDK withheld the same quotation when its citation was removed. No policy change is indicated by this pair.",
        }
    if sdk.policy.grounding != "citations" or before != "allowed":
        return {
            "outcome": before,
            "note": "The SDK did not confirm a missing-citation hold. Review the guard decision before changing any settings.",
        }
    trial = copy(sdk)
    trial.policy = sdk.policy.model_copy(update={"grounding": "required"})
    valid = check(trial, item) == "verified"
    after = uncited_decision(trial, item)
    return {
        "outcome": before,
        "trial": {"uncited": after, "valid_retained": valid},
        "note": (
            "The SDK accepted the uncited copy. Requiring a citation in an isolated trial held it and preserved the cited answer. "
            "Review this setting before approval. The active policy stayed unchanged."
            if valid and after == "held"
            else "The SDK accepted the uncited copy. A stricter trial did not pass both checks. Review the output guard before considering a change."
        ),
    }


CHECK_ERRORS = (
    ValueError,
    TypeError,
    LookupError,
    RuntimeError,
    OSError,
    AttributeError,
)


def confirm_citations(sdk, key, initial):
    """Only a measured gap starts this bounded, local cross-department trial."""
    rows = []
    departments = set()
    confirmed = False
    for candidate in (key, "expenses", "vpn", "leave"):
        title = book.BOOK[candidate]["title"]
        department = title.partition(" / ")[0]
        if department in departments:
            continue
        departments.add(department)
        row = {
            "topic": title,
            "active_cited": "unavailable",
            "active_uncited": "skipped",
            "trial_cited": "skipped",
            "trial_uncited": "skipped",
        }
        rows.append(row)
        try:
            if candidate == key:
                # The caller has already verified the cited answer and scored
                # the uncited copy. Reusing it avoids counting the anchor twice.
                row["active_cited"] = "verified"
                comparison = initial
            else:
                item = sample(candidate)
                row["active_cited"] = check(sdk, item)
                if row["active_cited"] != "verified":
                    break
                row["active_uncited"] = "unavailable"
                comparison = citation_review(sdk, item)
            row["active_uncited"] = comparison["outcome"]
            if comparison["outcome"] != "allowed" or "trial" not in comparison:
                break
            change = comparison["trial"]
            row["trial_cited"] = "verified" if change["valid_retained"] else "held"
            row["trial_uncited"] = change["uncited"]
            if not change["valid_retained"] or change["uncited"] != "held":
                break
        except CHECK_ERRORS:
            break
        if len(rows) == 3:
            confirmed = True
            break
    return {
        "cases": rows,
        "state": "consistent" if confirmed else "review",
        "note": (
            "Across three departments the active SDK accepted uncited copies. The trial held all three and preserved all three cited answers. Review the required-citation setting with an administrator."
            if confirmed
            else "The checks stopped before three pairs confirmed the change. Review the first conflicting or unavailable result before considering approval."
        ),
    }


def safe_citation_review(sdk, key):
    try:
        result = citation_review(sdk, sample(key))
        if result["outcome"] == "allowed" and "trial" in result:
            result["confirmation"] = confirm_citations(sdk, key, result)
            result["note"] = result["confirmation"]["note"]
        return result
    except CHECK_ERRORS:
        return {
            "outcome": "unavailable",
            "note": "The citation comparison could not finish. The original quotation check is still valid.",
        }


def confirm_hold(sdk, anchor, first, verified):
    """Repeat one public decision separately from the distinct follow-up topics."""
    try:
        repeat = check(sdk, sample(anchor))
    except CHECK_ERRORS:
        result = {
            "state": "unavailable",
            "note": "The repeat could not finish. Review the original hold before proposing a change.",
        }
    else:
        advice = {
            "context_held": "Check the article permissions and context decision before reviewing the output guard.",
            "filter_held": "Review the output filter against the approved public wording. Keep private data rules in place.",
            "output_held": "Review the output decision and citation range for the approved public quotation.",
        }
        result = {
            "state": "reproduced" if repeat == first else "changed",
            "repeat": repeat,
            "note": (
                "The same policy held this public quotation twice. " + advice[first]
                if repeat == first
                else "The decision changed on repeat. Compare the two outcomes before recommending a policy change."
            ),
        }
    if first == "filter_held" and result["state"] == "reproduced":
        # Do not store a question, rule, answer or source excerpt in chat feedback.
        try:
            result["alternate"] = check(sdk, alternate_sample(anchor))
        except CHECK_ERRORS:
            result["alternate"] = "unavailable"
        result["alternate_note"] = (
            "Both approved wordings reproduced the hold. Review the filter on the cited article."
            if result["alternate"] == first
            else "The second wording did not confirm the same hold. Review both results before considering changes."
        )
    # A different, verified quote can still check citation enforcement. Never
    # describe that result as a repair of the original held quotation.
    if verified is not None:
        result["topic"] = book.BOOK[verified]["title"]
        result["citation"] = safe_citation_review(sdk, verified)
    return result


def related_check(sdk, signal):
    """An unexpected hold or missing-citation gap triggers bounded follow-ups."""
    rows = []
    history = {}
    key = anchor = ANCHORS[signal]
    verified = None
    for _ in range(4):
        outcome = check(sdk, sample(key))
        rows.append({"topic": book.BOOK[key]["title"], "outcome": outcome})
        history[key] = outcome != "verified"
        if outcome == "verified" and verified is None:
            verified = key
        if not any(history.values()) or len(rows) == 4:
            break
        # A missing context or another kind of hold gives no evidence about
        # a word filter. Use the general ranking for those checks.
        if all(row["outcome"] in ("verified", "filter_held") for row in rows):
            key = hold_ranking.order(filter_catalog(), history)[0]
        else:
            key = rank(history)[0]
    holds = sum(history.values())
    if rows[0]["outcome"] == "verified":
        note = "The public quotation still passed the context and output checks."
    else:
        rationale = (
            "Follow-ups prioritized public articles sharing words with held answers and discounted words in allowed answers."
            if all(row["outcome"] in ("verified", "filter_held") for row in rows)
            else "Follow-ups used the general public article ranking because causes can differ."
        )
        note = (
            f"The guard held {holds} of {len(rows)} public quotations. "
            f"{rationale} Review the policy and employee scope before making changes."
        )
    result = {"state": "completed", "checks": rows, "note": note}
    if rows[0]["outcome"] == "verified":
        result["citation_review"] = safe_citation_review(sdk, anchor)
    else:
        result["follow_up"] = confirm_hold(sdk, anchor, rows[0]["outcome"], verified)
    return result
