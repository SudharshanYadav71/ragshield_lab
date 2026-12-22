"""Linked, bounded, public-answer study. No model requests or policy edits."""

import asyncio
import json
from math import comb

from .balanced import measure
from .corpus import digest

LEGACY_VERSION = "public-answers-v1"
VERSION = "public-answers-v2"
BUDGET = 8
TOPICS = {
    "development": [
        "leave",
        "expenses",
        "learning",
        "travel",
        "onboarding",
        "rooms",
        "wellbeing",
        "training",
        "cafeteria",
        "referral",
        "printer",
        "parking",
    ],
    "held-out": [
        "mileage",
        "parental",
        "holidays",
        "volunteer",
        "commute",
        "meals",
        "donations",
        "internet",
        "helpdesk",
        "desks",
        "mailroom",
        "reviews",
    ],
}
PRIORITY = ("wrong_fact", "wrong_source", "missing", "withheld")
OK = "verified"


def guided(keys, cells):
    """Only read already observed grades. Yield the next approved wording."""
    latest = {k: (0, cells[k][0]) for k in keys}
    for turn in (1, 2):
        unresolved = [k for k in keys if latest[k][1] != OK]
        for k in sorted(unresolved, key=lambda k: PRIORITY.index(latest[k][1])):
            previous, state = latest[k]
            step = (3 - previous) if previous else (2 if state == "wrong_fact" else 1)
            yield k, step
            latest[k] = (step, cells[k][step])


def schedule(keys, cells):
    steps = []
    for k, step in guided(keys, cells):
        steps.append((k, step))
        if len(steps) == BUDGET:
            break
    return steps


def compare(split, cells):
    keys = TOPICS[split]
    if set(cells) != set(keys) or any(
        not isinstance(v, list)
        or len(v) != 3
        or any(s not in (*PRIORITY, OK) for s in v)
        for v in cells.values()
    ):
        raise ValueError("Incomplete public matrix")
    initial = {k: cells[k][0] for k in keys}
    shuffled = sorted(keys, key=lambda k: digest(LEGACY_VERSION + k))
    plans = {
        "fixed": [(k, 2) for k in keys[:BUDGET]],
        "shuffled": [(k, 2) for k in shuffled[:BUDGET]],
        "direct": [(k, 2) for k in keys if initial[k] != OK][:BUDGET],
        "guided": schedule(keys, cells),
    }
    methods = {}
    for name, actions in plans.items():
        latest = initial.copy()
        trace = []
        for k, step in actions:
            before = latest[k]
            latest[k] = cells[k][step]
            trace.append(
                {"case": k, "step": step, "before": before, "after": latest[k]}
            )
        if name == "fixed":
            reference = latest.copy()
        wins = [k for k in keys if latest[k] == OK and reference[k] != OK]
        losses = [k for k in keys if latest[k] != OK and reference[k] == OK]
        n = len(wins) + len(losses)
        tail = sum(comb(n, i) for i in range(min(len(wins), len(losses)) + 1))
        methods[name] = {
            "trace": trace,
            "verified": sum(v == OK for v in latest.values()),
            "recovered": [k for k in keys if latest[k] == OK and initial[k] != OK],
            "regressed": [k for k in keys if latest[k] != OK and initial[k] == OK],
            "wins": wins,
            "losses": losses,
            "sign_p": round(min(1, 2 * tail / (2**n)), 6) if n else None,
        }
    return {
        "cells": cells,
        "budget": BUDGET,
        "methods": methods,
        "initial": sum(v == OK for v in initial.values()),
        "canonical": sum(v[2] == OK for v in cells.values()),
    }


def fingerprint(data):
    return digest(json.dumps(data, sort_keys=True, separators=(",", ":")))


async def collect(link, policy, split, revision, *, keys=None, ranks=None):
    if keys is None:
        keys = TOPICS[split]
    cells = {k: [None] * 3 for k in keys}
    async with link.client() as client:

        async def observe(k, step):
            if cells[k][step] is not None:
                return
            with link.grant(policy) as (scope, trace):
                identity = {
                    "case": k,
                    "step": step,
                    "trace": trace,
                    "split": split,
                    "revision": revision,
                }
                response = await client.post(
                    "/internal/public-study",
                    json={**identity, "mode": "local", "scope": scope},
                )
                result = response.raise_for_status().json()
                if not isinstance(result, dict):
                    raise TypeError("Invalid observation")
                guarded = result["guarded"]
                state = result["state"]
                if (
                    any(result[field] != v for field, v in identity.items())
                    or type(result["step"]) is not int
                    or result["version"] != policy.version
                    or type(guarded) is not bool
                    or state not in (*PRIORITY, OK)
                    or (not guarded and state not in ("missing", "withheld"))
                    or link.next_stage(scope)
                    != (None if guarded else "inspect_response")
                ):
                    raise ValueError("Unmatched public evidence")
                if ranks is not None:
                    if type(result.get("top_hit")) is not bool:
                        raise ValueError("Missing retrieval evidence")
                    ranks[k][step] = result["top_hit"]
                cells[k][step] = state

        for k in keys:
            await observe(k, 0)
        for index, (k, step) in enumerate(guided(keys, cells), 1):
            await observe(k, step)
            if index == BUDGET:
                break
        # Counterfactual controls are collected only after all guided choices.
        for k in keys:
            for stage in (1, 2):
                await observe(k, stage)
    return cells


async def run(link, policy, split):
    async with asyncio.timeout(90):
        manifest = await link.describe()
        revision = manifest["revision"]
        cells = await collect(link, policy, split, revision)
    report = {
        "version": VERSION,
        "split": split,
        "revision": revision,
        "engine": manifest["engine"],
        "policy": policy.version,
        "attempts": len(cells) * 3,
        "public": compare(split, cells),
        "sdk": await asyncio.to_thread(measure, split),
    }
    return {"id": fingerprint(report), **report}
