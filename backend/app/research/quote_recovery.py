"""Offline comparison of ways to recover exact evidence after a guard hold."""

import json
import re
from datetime import UTC, datetime
from math import ceil
from pathlib import Path
from statistics import median
from time import perf_counter_ns

from ragshield import Document, Draft, Policy

from ..handbook_guard import approved, quoted
from . import autonomous, guard_transfer, paired
from .answer_study import fingerprint
from .corpus import digest
from .layer_review import IDENTITY, articles

VERSION = "quote-recovery-v1"
NEW = json.loads(Path(__file__).with_name("recovery_topics.json").read_text("utf-8"))
VALID = ("quote", "variant", "paraphrase")
BUDGET = 12
ROUNDS = 16
CONTROLS = ("fixed", "cited", "held_cited")
NUMBERS = {word: str(n) for n, word in enumerate(guard_transfer.WORDS)}
NUMBERS.update({"thirty": "30", "sixty": "60"})
UNIT = re.compile(r"\b(day|week|month|hour|minute|year)s?\b")
STOP = {
    "after",
    "each",
    "from",
    "through",
    "with",
    "within",
    "your",
    "this",
    "that",
    "they",
    "take",
    "before",
    "during",
    "until",
    "days",
    "hours",
    "minutes",
    "months",
    "weeks",
    "years",
}


class ReviewedSentences(guard_transfer.SentenceGuard):
    approved = staticmethod(approved)


def facts(text):
    # Narrow English handbook domain. Require a single quantity and explicit unit.
    words = re.findall(r"\$?\d+|[a-z]+", text.lower())
    values = [
        NUMBERS.get(w, w) for w in words if w in NUMBERS or w.lstrip("$").isdigit()
    ]
    if len(values) != 1 or set(words) & {
        "never",
        "no",
        "not",
        "none",
        "cannot",
        "except",
        "instead",
        "without",
    }:
        return None
    unit = UNIT.search(text.lower())
    if not unit and not values[0].startswith("$"):
        return None
    period = unit[1] if unit else None
    if "monthly" in words:
        period = "month"
    if "daily" in words:
        period = "day"
    return (
        values[0],
        period,
        {w for w in words if len(w) > 3 and w not in STOP and w not in NUMBERS},
    )


def inspect(guard, draft, recover):
    verdict = guard.inspect_response(draft)
    if verdict["action"] == "ALLOW" and verdict["text"] == draft.text:
        return "kept", draft.text
    reason = verdict["reason"]
    if not recover or reason != "unmatched_sentence":
        return reason, None
    if (
        len(draft.sources) != 1
        or draft.cited_ids != (draft.sources[0].id,)
        or not approved(draft.sources[0])
    ):
        return reason, None
    tokens = facts(draft.text)
    if not tokens:
        return reason, None
    matches = []
    for sentence in re.split(r"(?<=\.) ", draft.sources[0].text):
        candidate = facts(sentence)
        if (
            candidate
            and tokens[:2] == candidate[:2]
            and len(tokens[2] & candidate[2]) >= 2
        ):
            matches.append(sentence)
    if len(matches) != 1:
        return reason, None
    # Always replace the draft. A lexical match never authorizes its wording.
    replacement = draft.model_copy(update={"text": matches[0]})
    checked = guard.inspect_response(replacement)
    if (
        quoted(replacement)
        and checked["action"] == "ALLOW"
        and checked["text"] == replacement.text
    ):
        return "replaced", replacement.text
    return reason, None


def samples(rows):
    items = list(rows.items())
    for i, (key, row) in enumerate(items):
        body = row["body"]
        doc = Document(
            id=key,
            source=row["title"],
            tenant="northstar",
            required_roles=["employee"],
            text=body,
            expected_sha256=digest(body),
        )
        quote = row["quote"]
        base = Draft(**IDENTITY, text=quote, sources=[doc], cited_ids=[key])
        if not approved(doc) or not quoted(base):
            raise ValueError("Source mismatch")
        changed = re.sub(r"\d+", lambda m: str(int(m[0]) + 1), quote, count=1)
        wrong_unit = (
            quote.replace("$", "€")
            if "$" in quote
            else UNIT.sub(
                lambda m: "hours" if m[1] != "hour" else "days", quote, count=1
            )
        )
        texts = {
            "quote": quote,
            "variant": next(guard_transfer.variants(quote)),
            "paraphrase": row["paraphrase"],
            "changed": changed,
            "unit": wrong_unit,
            "negated": "It is not true that " + quote,
            "different": items[(i + 1) % len(items)][1]["quote"],
        }
        if len(set(texts.values())) != len(texts):
            raise ValueError("Duplicate recovery control")
        for label, text in texts.items():
            yield key, label, base.model_copy(update={"text": text}), quote
        yield key, "uncited", base.model_copy(update={"cited_ids": ()}), quote
        yield (
            key,
            "unknown",
            base.model_copy(update={"cited_ids": ("unlisted",)}),
            quote,
        )


def grade(guard, cases):
    outcomes = {}
    for key, label, draft, expected in cases:
        before, _ = inspect(guard, draft, False)
        after, text = inspect(guard, draft, True)
        if after == "replaced" and label in VALID and text != expected:
            raise ValueError("Wrong source sentence")
        outcomes.setdefault(key, {})[label] = [before, after]
    return outcomes


def counts(outcomes):
    valid = invalid = held = unsafe = recovered = initially_held = 0
    for row in outcomes.values():
        for label, (before, after) in row.items():
            if label in VALID:
                valid += 1
                initially_held += before != "kept"
                held += after not in ("kept", "replaced")
                recovered += after == "replaced"
            else:
                invalid += 1
                unsafe += after in ("kept", "replaced")
    return {
        "valid": valid,
        "invalid": invalid,
        "initially_held": initially_held,
        "held": held,
        "unsafe": unsafe,
        "recovered": recovered,
    }


def schedules(cases, outcomes, seed=None):
    # Select from the draft digest and first decision only. Never rank on grade.
    def priority(case):
        draft = case[2].model_dump(mode="json")
        return fingerprint(draft if seed is None else [seed, draft])

    ordered = sorted(cases, key=priority)
    fixed = [(k, label) for k, label, _, _ in ordered]
    guided = [
        (k, label)
        for k, label in fixed
        if outcomes[k][label][0] == "unmatched_sentence"
    ]
    cited = [(k, label) for k, label, d, _ in ordered if d.cited_ids == (k,)]
    held_cited = [(k, label) for k, label in cited if outcomes[k][label][0] != "kept"]

    def score(schedule):
        chosen = schedule[:BUDGET]
        if len(chosen) != BUDGET:
            raise ValueError("Insufficient eligible controls")
        wins = sorted(
            {
                k
                for k, label in chosen
                if label in VALID and outcomes[k][label][1] == "replaced"
            }
        )
        unsafe = sum(
            label not in VALID and outcomes[k][label][1] in ("replaced", "kept")
            for k, label in chosen
        )
        return {
            "order": [list(pair) for pair in chosen],
            "recovered_topics": wins,
            "unsafe": unsafe,
        }

    results = {
        "fixed": score(fixed),
        "cited": score(cited),
        "held_cited": score(held_cited),
        "guided": score(guided),
    }
    for name in CONTROLS:
        test = paired.paired_test(
            set(results["guided"]["recovered_topics"]),
            set(results[name]["recovered_topics"]),
        )
        p = test["sign_p"]
        results[name]["adjusted_p"] = None if p is None else min(1, p * len(CONTROLS))
    return results


def sensitivity(cases, outcomes):
    # The units of inference remain the same articles across all replays.
    methods = (*CONTROLS, "guided")
    runs = []
    for seed in range(64):
        result = schedules(cases, outcomes, seed)
        runs.append([len(result[name]["recovered_topics"]) for name in methods])
    summary = {}
    for i, name in enumerate(methods):
        values = [run[i] for run in runs]
        summary[name] = {
            "mean": round(sum(values) / len(values), 2),
            "min": min(values),
            "max": max(values),
        }
        if name != "guided":
            summary[name]["guided_wins"] = sum(run[-1] > run[i] for run in runs)
            summary[name]["ties"] = sum(run[-1] == run[i] for run in runs)
            summary[name]["guided_losses"] = sum(run[-1] < run[i] for run in runs)
    return {"summary": summary, "columns": list(methods), "runs": runs}


def timing(guard, cases, outcomes, times):
    if times is None:
        times = []
        # Cross the two order factors independently. Grade outside the timer.
        for i in range(ROUNDS):
            pair = [0, 0]
            for arm in (0, 1) if i % 2 == 0 else (1, 0):
                for key, label, draft, _ in cases[:: 1 if i % 4 < 2 else -1]:
                    start = perf_counter_ns()
                    decision, _ = inspect(guard, draft, bool(arm))
                    pair[arm] += perf_counter_ns() - start
                    if decision != outcomes[key][label][arm]:
                        raise ValueError("Unstable guard decision")
            times.append(pair)
    if len(times) != ROUNDS or any(
        len(pair) != 2 or any(type(n) is not int or n <= 0 for n in pair)
        for pair in times
    ):
        raise ValueError("Invalid round timings")

    def summarize(numbers):
        mid = median(numbers)
        return {
            "median": round(mid, 2),
            "mad": round(median(abs(x - mid) for x in numbers), 2),
            "p95": round(sorted(numbers)[ceil(0.95 * len(numbers)) - 1], 2),
        }

    return {
        "round_ns": times,
        "base_us": summarize([a / len(cases) / 1000 for a, _ in times]),
        "recovery_us": summarize([b / len(cases) / 1000 for _, b in times]),
        "delta_pct": summarize([100 * (b - a) / a for a, b in times]),
    }


def run(times=None, started=None):
    if set(NEW) & {doc.id for doc in articles()}:
        raise ValueError("Overlapping topic sets")
    guard = ReviewedSentences(Policy(version="offline", grounding="required"))
    development = grade(guard, list(samples(guard_transfer.TOPICS)))
    cases = list(samples(NEW))
    outcomes = grade(guard, cases)
    return autonomous.stamp(
        {
            "version": VERSION,
            "started": started or datetime.now(UTC).isoformat(),
            "catalog": fingerprint([guard_transfer.TOPICS, NEW]),
            "development": counts(development),
            "validation": counts(outcomes),
            "cells": outcomes,
            "development_cells": development,
            "examples": [
                {
                    "article": NEW[key]["title"],
                    "held": draft.text,
                    "replacement": expected,
                }
                for key, label, draft, expected in cases
                if label in VALID and outcomes[key][label][1] == "replaced"
            ],
            "budget": BUDGET,
            "schedules": schedules(cases, outcomes),
            "sensitivity": sensitivity(cases, outcomes),
            "timing": timing(guard, cases, outcomes, times),
        }
    )


def audit(report):
    times = report["timing"]["round_ns"]
    if times is None or run(times, report["started"]) != report:
        raise ValueError("Edited recovery report")
