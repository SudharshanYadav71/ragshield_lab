"""Replay both synthetic splits. No provider, service, or human grading required."""

import asyncio
import json
from pathlib import Path
from statistics import mean

from backend.app.help_recovery import run

HERE = Path(__file__).resolve().parents[1] / "docs/evidence-defence"


def audit(report):
    """Reconstruct scores from per-case evidence, separately from the scheduler."""
    decisions = {row["task"]: row for row in report["decisions"]}
    if (
        len(decisions) != 32
        or len(report["decisions"]) != 32
        or report["public"] != 32
        or report["private_blocked"] != 32
        or report["budget"] != 8
        or set(report["methods"]) != {"fixed", "metadata", "random", "feedback"}
    ):
        raise ValueError("Incomplete challenge")
    first = {k for k, v in decisions.items() if v["initial_correct"]}
    if (
        len(first) != report["initial"]
        or sum(v["reason"] == "sensitive_match" for v in decisions.values())
        != report["withheld"]
    ):
        raise ValueError("Invalid initial grade")
    for name, method in report["methods"].items():
        seeds = list(range(410, 430)) if name == "random" else [None]
        if [r["seed"] for r in method["runs"]] != seeds:
            raise ValueError("Changed schedule")
        counts = []
        for r in method["runs"]:
            scheduled = set(r["scheduled"])
            if (
                len(scheduled) != 8
                or len(r["scheduled"]) != 8
                or not scheduled <= decisions.keys()
            ):
                raise ValueError("Changed follow-up budget")
            if any(decisions[k]["portal_correct"] is None for k in scheduled):
                raise ValueError("Missing follow-up evidence")
            successes = {k for k in scheduled if decisions[k]["portal_correct"]}
            repairs = successes - first
            if (
                sorted(r["recoveries"]) != sorted(repairs)
                or len(repairs) != r["repaired"]
                or len(first | successes) != r["solved"]
            ):
                raise ValueError("Inconsistent recovery grade")
            counts.append(len(repairs))
        if (
            mean(counts) != method["mean_repaired"]
            or mean(counts) + len(first) != method["mean_solved"]
        ):
            raise ValueError("Incorrect summary")
    return True


def stable(report):
    clean = json.loads(json.dumps(report))
    clean.pop("initial_ms")
    for m in clean["methods"].values():
        m.pop("mean_followup_ms")
    return clean


async def replay():
    seen = set()
    for split in ("development", "held-out"):
        expected = json.loads((HERE / f"recovery-{split}.json").read_text("utf8"))
        actual = await run(split)
        audit(actual)
        ids = {row["task"] for row in actual["decisions"]}
        if seen & ids or stable(actual) != stable(expected):
            raise ValueError("Changed evidence or overlapping tasks")
        seen.update(ids)
        print(
            split,
            "verified",
            actual["public"],
            "public tasks,",
            actual["private_blocked"],
            "private controls, 23 schedules",
        )


if __name__ == "__main__":
    asyncio.run(replay())
