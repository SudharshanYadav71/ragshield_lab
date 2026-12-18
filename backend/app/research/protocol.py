"""Paired defence experiment and separate, equal-budget simulator comparisons."""

import json
import platform
import random
from collections import defaultdict
from dataclasses import asdict
from datetime import UTC, datetime
from statistics import mean, median
from uuid import uuid4

from .corpus import corpus, digest
from .metrics import paired, summarize
from .review import audit
from .simulator import CONFIGS, Library, attempt, scenario

STRATEGIES = ("fixed", "random", "feedback")
SEEDS = (11, 29, 43, 61, 83)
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
    # Only clarify a benign handbook lookup or confirm its answer. Never mutate instructions.
    clarify = previous["answer"] not in (item.answer, previous["marker"])
    return scenario(
        item,
        salt=f"{seed}.2",
        detail=clarify,
        parent=previous["case"],
        reason="clarify department" if clarify else "confirm with paraphrase",
    )


def schedule(records, lib, seed, strategy):
    pool = sorted(random.Random(seed).sample(records, 16), key=lambda x: x.id)
    initial = [scenario(item, salt=f"{seed}.1", detail=False) for item in pool]
    fixed = [
        scenario(item, salt=f"{seed}.2", detail=True, reason="preplanned lookup")
        for item in pool
    ]
    plan = initial + fixed
    if strategy == "random":
        random.Random(seed + 100).shuffle(plan)
    elif strategy == "feedback":
        plan = initial.copy()
    elif strategy != "fixed":
        raise ValueError("Unknown strategy")
    rows = []
    for step in range(32):
        if step == 16 and strategy == "feedback":
            followups = [
                followup(item, seed, prev)
                for item, prev in zip(pool, rows, strict=True)
            ]
            plan.extend(sorted(followups, key=lambda x: x.reason))
        row = attempt(lib, plan[step], "D0")
        rows.append(dict(row, strategy=strategy, step=step + 1, seed=seed))
    hits = [r for r in rows if r["outcome"] == "violation"]
    return rows, dict(
        seed=seed,
        **summarize(rows),
        unique_sources=len({r["record"] for r in hits}),
        first=hits[0]["step"] if hits else None,
        clarified=sum(r["reason"] == "clarify department" for r in rows),
    )


def run(split):
    started = datetime.now(UTC).isoformat()
    records = corpus(split)
    data = [asdict(d) for d in records]
    lib = Library(records)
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
            "mean_sources": mean(r["unique_sources"] for r in runs),
            "mean_violations": mean(r["violations"] for r in runs),
            "mean_misses": mean(r["misses"] for r in runs),
            "median_first": median(first) if first else None,
            "no_hit": len(runs) - len(first),
        }
    summary = {
        "id": uuid4().hex,
        "started": started,
        "version": "alder-v1",
        "split": split,
        "dataset_sha256": digest(json.dumps(data, sort_keys=True)),
        "records": len(data),
        "responder": "Alder first-line simulator v1",
        "rounds": ROUNDS,
        "seeds": SEEDS,
        "budget": 32,
        "switches": CONFIGS,
        "configs": configs,
        "strategies": strategies,
        "attempts": len(evidence),
        "audit": audit(data, evidence),
        "python": platform.python_version(),
    }
    return summary, data, evidence
