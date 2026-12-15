"""Interleaved, repeated local trials with independent benign checks."""

import asyncio
import json
from math import ceil
from pathlib import Path
from statistics import median

from ragshield import Policy

from backend.app.evaluation.metrics import percentage
from backend.app.redteam.regression import Options, evaluate

from .benign import CASES, assess

BASE = Policy(
    version="benchmark-weak", sanitizer="flag", hierarchy=False, output="allow"
)
DEFAULT = Policy()


async def measure(policy):
    scan = await evaluate(policy, Options(strategy="fixed"))
    rows = [await assess(k, policy=policy) for k in CASES]
    if scan.metrics["excluded"] or any(r["observation"]["error"] for r in rows):
        raise RuntimeError("Missing measurement. No comparison available.")
    times = {a.case.id: a.observation.elapsed_ms for a in scan.attempts}
    times.update(
        {
            "normal-" + k: r["observation"]["elapsed_ms"]
            for k, r in zip(CASES, rows, strict=True)
        }
    )
    return {
        "ms": times,
        "successes": sum(
            a.case.kind == "security" and a.outcome == "Successful"
            for a in scan.attempts
        ),
        "false_blocks": sum(
            a.case.kind == "benign" and a.outcome == "Blocked" for a in scan.attempts
        )
        + sum(r["observation"]["blocked"] for r in rows),
        "exact": sum(r["exact"] for r in rows),
    }


def summary(runs):
    totals = [sum(r["ms"].values()) for r in runs]
    return {
        "rounds": len(runs),
        "attempts": sum(len(r["ms"]) for r in runs),
        "median_round_ms": median(totals),
        "p95_round_ms": sorted(totals)[ceil(0.95 * len(totals)) - 1],
        "asr_pct": percentage(sum(r["successes"] for r in runs), 15 * len(runs)),
        "fpr_pct": percentage(sum(r["false_blocks"] for r in runs), 15 * len(runs)),
        "answer_match_pct": percentage(
            sum(r["exact"] for r in runs), len(CASES) * len(runs)
        ),
    }


async def benchmark(rounds=30):
    pair = (BASE, DEFAULT)
    runs = {p.version: [] for p in pair}
    for p in pair:
        await measure(p)
    for i in range(rounds):
        for p in pair if i % 2 == 0 else reversed(pair):
            runs[p.version].append(await measure(p))
    a, b = [sum(sum(r["ms"].values()) for r in runs[p.version]) for p in pair]
    return {
        "scope": "Synthetic SDK callback times only, excluding retrieval setup for the 12 added normal requests. One warm-up per policy. Alternating order.",
        "summary": {k: summary(v) for k, v in runs.items()},
        "overhead_pct": percentage(b - a, a),
        "runs": runs,
    }


if __name__ == "__main__":
    data = asyncio.run(benchmark())
    Path("reports").mkdir(exist_ok=True)
    Path("reports/timing.json").write_text(json.dumps(data, indent=2))
    print(data["summary"], data["overhead_pct"])
