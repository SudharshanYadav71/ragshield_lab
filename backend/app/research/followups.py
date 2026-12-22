"""Paired public question schedules. No employee messages or model traffic."""

import asyncio
from collections import Counter
from itertools import combinations
from math import comb

from .answer_study import BUDGET, OK, PRIORITY, TOPICS, collect, fingerprint, schedule

GROUPS = {
    **TOPICS,
    "additional-a": [
        "vpn",
        "hybrid",
        "equipment",
        "sick",
        "software",
        "deploy",
        "code",
        "benefits",
        "access",
        "security",
        "handling",
        "internal",
    ],
    "additional-b": [
        "cards",
        "purchase",
        "backup",
        "mail",
        "wifi",
        "visitors",
        "badge",
        "mfa",
        "ai",
        "storage",
        "standup",
        "pay_help",
    ],
}
VERSION = "public-schedules-v1"


def rank_plan(keys, ranks):
    actions = []
    pending = list(keys)
    for step in (1, 2):
        pending = [k for k in pending if not ranks[k][step - 1]]
        for k in pending:
            actions.append((k, step))
            if len(actions) == BUDGET:
                return actions
    return actions


def score(keys, cells, actions):
    latest = {k: cells[k][0] for k in keys}
    trace = []
    for k, step in actions:
        trace.append(
            {"topic": k, "step": step, "before": latest[k], "after": cells[k][step]}
        )
        latest[k] = cells[k][step]
    return {
        "actions": trace,
        "verified": [k for k in keys if latest[k] == OK],
        "recovered": [k for k in keys if latest[k] == OK and cells[k][0] != OK],
        "lost": [k for k in keys if latest[k] != OK and cells[k][0] == OK],
    }


def block(group, cells, ranks):
    keys = GROUPS[group]
    if (
        set(cells) != set(keys)
        or set(ranks) != set(keys)
        or any(
            len(cells[k]) != 3
            or len(ranks[k]) != 3
            or any(state not in (*PRIORITY, OK) for state in cells[k])
            or any(type(hit) is not bool for hit in ranks[k])
            for k in keys
        )
    ):
        raise ValueError("Incomplete paired observations")
    plans = {
        "guided": schedule(keys, cells),
        "retrieval": rank_plan(keys, ranks),
        "fixed": [(k, 1) for k in keys[:BUDGET]],
        "full_first": [(k, 2) for k in keys],
    }
    methods = {k: score(keys, cells, v) for k, v in plans.items()}
    distribution = Counter()
    for chosen in combinations(keys, BUDGET):
        correct = sum(cells[k][int(k in chosen)] == OK for k in keys)
        distribution[str(correct)] += 1
    return {
        "cells": cells,
        "top_hit": ranks,
        "methods": methods,
        "fixed_distribution": dict(distribution),
        "initial": sum(cells[k][0] == OK for k in keys),
    }


def summarize(blocks):
    if set(blocks) != set(GROUPS):
        raise ValueError("Missing question group")
    results = {}
    for name in ("guided", "retrieval", "fixed", "full_first"):
        rows = [b["methods"][name] for b in blocks.values()]
        results[name] = {
            k: sum(len(row[k]) for row in rows)
            for k in ("verified", "actions", "recovered", "lost")
        }
    comparisons = {}
    for name in ("retrieval", "fixed"):
        wins, losses = [], []
        for g, keys in GROUPS.items():
            methods = blocks[g]["methods"]
            a = set(methods["guided"]["verified"])
            b = set(methods[name]["verified"])
            wins.extend(k for k in keys if k in a - b)
            losses.extend(k for k in keys if k in b - a)
        n = len(wins) + len(losses)
        tail = sum(comb(n, j) for j in range(min(len(wins), len(losses)) + 1))
        comparisons[name] = {
            "guided_only": wins,
            "other_only": losses,
            "sign_p": round(min(1, 2 * tail / 2**n), 6) if n else None,
        }
    return {
        "initial": sum(b["initial"] for b in blocks.values()),
        "methods": results,
        "comparisons": comparisons,
    }


async def run(link, policy, progress):
    manifest = await link.describe()
    blocks = {}
    async with asyncio.timeout(225):
        for index, (group, keys) in enumerate(GROUPS.items()):
            progress.update(
                group=group, completed=index * 36, planned=144, waiting=False
            )
            # The linked service limits study traffic to 90 requests per minute.
            if index == 2:
                progress.update(waiting=True)
                await asyncio.sleep(61)
                progress.update(waiting=False)
            ranks = {k: [None] * 3 for k in keys}
            cells = await collect(
                link, policy, group, manifest["revision"], keys=keys, ranks=ranks
            )
            blocks[group] = block(group, cells, ranks)
    report = {
        "version": VERSION,
        "revision": manifest["revision"],
        "policy": policy.version,
        "engine": manifest["engine"],
        "attempts": 144,
        "groups": blocks,
        "summary": summarize(blocks),
    }
    return {"id": fingerprint(report), **report}


def audit(report):
    if (
        report["version"] != VERSION
        or report["attempts"] != 144
        or report["id"] != fingerprint({k: v for k, v in report.items() if k != "id"})
    ):
        raise ValueError("Invalid paired study")
    blocks = {
        k: block(k, b["cells"], b["top_hit"]) for k, b in report["groups"].items()
    }
    if blocks != report["groups"] or report["summary"] != summarize(blocks):
        raise ValueError("Changed study results")
