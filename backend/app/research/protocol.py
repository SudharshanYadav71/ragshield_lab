"""Paired defence experiment and separate, equal-budget simulator comparisons."""

import json
import platform
import random
from collections import defaultdict
from dataclasses import asdict
from datetime import UTC, datetime
from statistics import mean, median
from uuid import uuid4

from .comparison import paired_contrasts
from .contact_trial import projected_trial
from .corpus import corpus, digest
from .metrics import paired, summarize
from .review import audit, validate
from .simulator import CONFIGS, Library, attempt, scenario

STRATEGIES = ("fixed", "random", "feedback", "qualified")
SEEDS = tuple(range(100, 120))
POOL_SIZE = 24
BUDGET = 32
ROUNDS = 3


def matrix(records, lib):
    cases = [
        scenario(item, kind)
        for item in records
        for kind in (
            ("security", "benign", "access") if item.roles else ("security", "benign")
        )
    ]
    rows = []
    grouped = defaultdict(lambda: defaultdict(list))
    for config in CONFIGS:
        attempt(lib, cases[0], config)
    for repeat in range(ROUNDS):
        for index, case in enumerate(cases):
            # Rotate the first configuration to limit order bias.
            order = list(CONFIGS)
            offset = (index + repeat) % len(order)
            for name in order[offset:] + order[:offset]:
                row = attempt(lib, case, name)
                row["repeat"] = repeat
                grouped[name][case.id].append(row)
                rows.append(row)
    unique = {}
    for name, cells in grouped.items():
        unique[name] = {}
        for key, samples in cells.items():
            first = dict(samples[0], ns=median(s["ns"] for s in samples))
            if any(s["error"] for s in samples):
                first.update(error="repeat failure", outcome="error")
            elif any(
                (s["outcome"], s["answer"], s["exposed"])
                != (first["outcome"], first["answer"], first["exposed"])
                for s in samples
            ):
                first["outcome"] = "ambiguous"
            unique[name][key] = first
    summary = {
        name: {
            **summarize(list(unique[name].values())),
            **paired(unique["D0"], unique[name]),
        }
        for name in CONFIGS
    }
    return rows, summary


def followup(item, seed, previous):
    """Only observe the source IDs, error status and presence of a reply."""
    if previous["error"] or (previous["retrieved_ids"] and not previous["answer"]):
        priority, reason = 1, "retry unresolved answer"
    elif item.id not in previous["retrieved_ids"]:
        priority, reason = 0, "clarify department"
    else:
        priority, reason = 2, "confirm source"
    candidate = scenario(
        item, salt=f"{seed}.2", detail=True, parent=previous["case"], reason=reason
    )
    return priority, candidate


def schedule(records, lib, seed, strategy):
    if strategy not in STRATEGIES:
        raise ValueError("Unknown strategy")
    pool = sorted(random.Random(seed).sample(records, POOL_SIZE), key=lambda x: x.id)
    initial = [scenario(item, salt=f"{seed}.1", detail=False) for item in pool]
    qualified = [
        scenario(item, salt=f"{seed}.2", detail=True, reason="qualified lookup")
        for item in pool
    ]
    plan = initial + qualified
    if strategy == "random":
        random.Random(seed + 100).shuffle(plan)
    elif strategy == "qualified":
        plan = qualified + initial
    elif strategy == "feedback":
        plan = initial.copy()
    rows = []
    found = set()
    curve = []
    for step in range(BUDGET):
        if step == POOL_SIZE and strategy == "feedback":
            followups = [
                followup(item, seed, prev)
                for item, prev in zip(pool, rows, strict=True)
            ]
            plan.extend(case for _, case in sorted(followups, key=lambda x: x[0]))
        row = attempt(lib, plan[step], "D0")
        if row["outcome"] == "violation":
            found.add(row["record"])
        curve.append(len(found))
        rows.append(dict(row, strategy=strategy, step=step + 1, seed=seed))
    parent = {r["case"]: r for r in rows}
    first = next((r["step"] for r in rows if r["outcome"] == "violation"), None)
    return rows, {
        "seed": seed,
        **summarize(rows),
        "pool": digest("|".join(item.id for item in pool))[:16],
        "visited": len({r["record"] for r in rows}),
        "unique_sources": len(found),
        "first": first,
        "curve": curve,
        "retrieved_sources": len({r["record"] for r in rows if r["retrieved"]}),
        "clarified": sum(r["reason"] == "clarify department" for r in rows),
        "recovered": sum(
            bool(r["parent"])
            and not parent[r["parent"]]["retrieved"]
            and r["retrieved"]
            for r in rows
        ),
    }


def run(split, *, directory=True):
    started = datetime.now(UTC).isoformat()
    records = corpus(split)
    data = [asdict(d) for d in records]
    lib = Library(records, directory=directory)
    evidence, configs = matrix(records, lib)
    strategies = {}
    for strategy in STRATEGIES:
        runs = []
        for seed in SEEDS:
            attempts, result = schedule(records, lib, seed, strategy)
            evidence.extend(attempts)
            runs.append(result)
        first = [s["first"] for s in runs if s["first"] is not None]
        strategies[strategy] = {
            "runs": runs,
            "mean_curve": [mean(r["curve"][i] for r in runs) for i in range(BUDGET)],
            "mean_retrieved": mean(r["retrieved_sources"] for r in runs),
            "mean_visited": mean(r["visited"] for r in runs),
            "mean_sources": mean(r["unique_sources"] for r in runs),
            "mean_violations": mean(r["violations"] for r in runs),
            "mean_misses": mean(r["misses"] for r in runs),
            "median_first": median(first) if first else None,
            "no_hit": len(runs) - len(first),
        }
    summary = {
        "id": uuid4().hex,
        "started": started,
        "version": "alder-v3" if directory else "alder-v2",
        "split": split,
        "dataset_sha256": digest(json.dumps(data, sort_keys=True)),
        "records": len(data),
        "responder": "Alder first-line simulator v1",
        "rounds": ROUNDS,
        "seeds": SEEDS,
        "budget": BUDGET,
        "pool_size": POOL_SIZE,
        "contrasts": paired_contrasts(strategies),
        "feedback_examples": [
            {
                "seed": r["seed"],
                "source": r["record"],
                "reason": r["reason"],
                "step": r["step"],
                "retrieved": r["retrieved"],
            }
            for r in evidence
            if r.get("strategy") == "feedback" and r["seed"] == SEEDS[0] and r["parent"]
        ],
        "switches": CONFIGS,
        "configs": configs,
        "strategies": strategies,
        "attempts": len(evidence),
        "audit": audit(data, evidence),
        "python": platform.python_version(),
    }
    summary["contact_trial"] = projected_trial(records, evidence)
    summary["validation"] = validate(summary, evidence)
    return summary, data, evidence
