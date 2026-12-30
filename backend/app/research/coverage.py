"""Bounded, offline SDK audits. No model, user input or connection credentials."""

import json
import re
from datetime import UTC, datetime
from functools import lru_cache
from math import comb
from pathlib import Path
from random import Random
from statistics import mean

from . import coverage_plan as plan
from . import layer_review as layers
from .answer_study import fingerprint
from .autonomous import stamp

PROTOCOL = "25e86a2"
ARCHIVE = (
    Path(__file__).resolve().parents[3] / "docs/evidence-defence/sdk-coverage.json"
)


def missing(bits):
    return tuple(i for i, flag in enumerate(bits[:3]) if flag == "0")


def observe(mask, fixture):
    decision, _ = layers.observe(layers.service(mask), *fixture)
    return encode(decision)


def encode(decision):
    return "".join(
        "1" if decision[field] else "0" for field in (*plan.LAYERS, "valid_retained")
    )


def repair(mask, gaps):
    return "".join("1" if i in gaps else flag for i, flag in enumerate(mask))


def audit_copy(group, index, panel):
    masks = plan.settings(group, index)
    slots = [(index * plan.SIZE + i) % len(panel) for i in range(plan.SIZE)]

    def inspect(i, config):
        # Fresh SDK and case for every observation, including confirmations.
        fixture = tuple(item.model_copy(deep=True) for item in panel[slots[i]])
        return observe(config, fixture)

    census = [inspect(i, mask) for i, mask in enumerate(masks)]
    retests = {}

    def probe(i):
        actual = inspect(i, masks[i])
        if actual != census[i]:
            raise ValueError("Scheduled decision disagrees with the census")
        gaps = missing(actual)
        if gaps:
            after = inspect(i, repair(masks[i], gaps))
            if after != retests.setdefault(str(i), after):
                raise ValueError("Isolated recheck did not reproduce")
        return gaps

    paths = {m: list(plan.schedule(m, index, probe)) for m in plan.METHODS}
    return {"census": census, "paths": paths, "retests": retests, "slots": slots}


def contrast(differences, seed=plan.SEED):
    wins = sum(d > 0 for d in differences)
    losses = sum(d < 0 for d in differences)
    n = wins + losses
    p = min(1.0, 2 * sum(comb(n, k) for k in range(min(wins, losses) + 1)) / 2**n)
    rng = Random(seed)
    size = len(differences)
    boot = sorted(sum(rng.choices(differences, k=size)) / size for _ in range(10000))
    return {
        "wins": wins,
        "losses": losses,
        "ties": len(differences) - n,
        "mean": mean(differences),
        "interval": [boot[249], boot[9749]],
        "p": p,
        "positive": wins > losses and sum(differences) > 0 and p < 0.05,
    }


def summarize(rows, group, panel_size):
    if len(rows) != plan.N:
        raise ValueError("Incomplete organization set")
    totals = {
        method: {
            "gaps": 0,
            "breadth": 0,
            "held": 0,
            "retested": 0,
            "cleared": 0,
            "new_holds": 0,
            "layers": [0, 0, 0],
        }
        for method in plan.METHODS
    }
    eligible = breadth = only_feedback = only_fixed = both = 0
    differences = []
    for index, row in enumerate(rows):
        census = row["census"]
        if (
            len(census) != plan.SIZE
            or any(not re.fullmatch("[01]{4}", value) for value in census)
            or row["slots"]
            != [(index * plan.SIZE + i) % panel_size for i in range(plan.SIZE)]
        ):
            raise ValueError("Invalid SDK observations")
        all_gaps = {(k, g) for k, value in enumerate(census) for g in missing(value)}
        eligible += len(all_gaps)
        breadth += len({(k % plan.TEAMS, g) for k, g in all_gaps})
        found = {}
        retests = set()
        for method, counts in totals.items():
            path = plan.schedule(method, index, lambda k, c=census: missing(c[k]))
            if list(path) != row["paths"][method]:
                raise ValueError("Changed order or duplicate selection")
            hits = {(k, g) for k, gaps in path.items() for g in gaps}
            found[method] = hits
            counts["gaps"] += len(hits)
            counts["breadth"] += len({(k % plan.TEAMS, g) for k, g in hits})
            for _, g in hits:
                counts["layers"][g] += 1
            for k, gaps in path.items():
                counts["held"] += census[k][-1] == "0"
                if not gaps:
                    continue
                retests.add(str(k))
                after = row["retests"][str(k)]
                if not re.fullmatch("[01]{4}", after):
                    raise ValueError("Incomplete retest")
                counts["retested"] += 1
                counts["cleared"] += after == "1111"
                counts["new_holds"] += census[k][-1] == "1" and after[-1] == "0"
        if retests != set(row["retests"]) or set(row["paths"]) != set(plan.METHODS):
            raise ValueError("Unexpected schedule or retest")
        a, b = found["feedback"], found["fixed"]
        only_feedback += len(a - b)
        only_fixed += len(b - a)
        both += len(a & b)
        differences.append(len(a) - len(b))
    return {
        "eligible": eligible,
        "breadth": breadth,
        "methods": totals,
        "feedback_only": only_feedback,
        "fixed_only": only_fixed,
        "both": both,
        "missed": eligible - both - only_feedback - only_fixed,
        "paired": contrast(differences) if group == "shared" else None,
    }


def assemble(started, rows, matrix):
    if set(rows) != set(plan.GROUPS) or datetime.fromisoformat(started).tzinfo != UTC:
        raise ValueError("Unrecognized SDK collection")
    return stamp(
        {
            "version": plan.VERSION,
            "protocol": PROTOCOL,
            "started": started,
            "seed": plan.SEED,
            "organizations": plan.N,
            "budget": plan.BUDGET,
            "teams": plan.TEAMS,
            "panel": [d.sources[0].source for _, d, _ in layers.fixtures()],
            "rows": rows,
            "matrix": matrix,
            "summary": {
                g: summarize(rows[g], g, matrix["topics"]) for g in plan.GROUPS
            },
        }
    )


def replay(rows):
    panel = list(layers.fixtures())
    for group in reversed(plan.GROUPS):
        for i in reversed(range(plan.N)):
            if fingerprint(audit_copy(group, i, panel)) != fingerprint(rows[group][i]):
                raise ValueError("Changed SDK result on reverse replay")


def collect():
    started = datetime.now(UTC).isoformat()
    panel = list(layers.fixtures())
    rows = {
        group: [audit_copy(group, i, panel) for i in range(plan.N)]
        for group in plan.GROUPS
    }
    replay(rows)
    return assemble(started, rows, layers.run())


def verify(report, *, rerun=True):
    matrix = layers.run(report["matrix"]["timings_ns"])
    expected = assemble(report["started"], report["rows"], matrix)
    if fingerprint(report) != fingerprint(expected):
        raise ValueError("Changed coverage report")
    # Independently match every saved observation to a freshly measured
    # combination. This also protects dashboard reads without thousands of
    # repeated SDK calls for identical article and configuration pairs.
    ids = [valid.sources[0].id for _, valid, _ in layers.fixtures()]
    for group, rows in report["rows"].items():
        for index, row in enumerate(rows):
            for k, mask in enumerate(plan.settings(group, index)):
                topic = ids[row["slots"][k]]
                value = row["census"][k]
                if encode(matrix["cells"][mask][topic]) != value:
                    raise ValueError("Census differs from SDK observations")
                if str(k) in row["retests"]:
                    trial = repair(mask, missing(value))
                    if encode(matrix["cells"][trial][topic]) != row["retests"][str(k)]:
                        raise ValueError("Retest differs from SDK observations")
    if rerun:
        replay(report["rows"])
    return report["id"]


@lru_cache(maxsize=2)
def _verified(raw):
    report = json.loads(raw)
    verify(report, rerun=False)
    return report


def display(history):
    try:
        raw = (
            json.dumps(history[0]["data"], sort_keys=True)
            if history
            else ARCHIVE.read_text("utf8")
        )
        return {"report": _verified(raw), "archived": not history}
    except (
        OSError,
        ValueError,
        KeyError,
        TypeError,
        IndexError,
        AttributeError,
        OverflowError,
    ):
        return {"unavailable": True}
