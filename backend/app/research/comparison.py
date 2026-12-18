"""Paired, descriptive schedule comparisons for a fixed synthetic corpus."""

import random
from math import comb
from statistics import mean


def paired_contrasts(methods):
    """Pair by seed and sample. Do not turn incomplete comparisons into improvements."""
    reference = {r["seed"]: r for r in methods["feedback"]["runs"]}
    results = {}
    for name, series in methods.items():
        if name == "feedback":
            continue
        other = {r["seed"]: r for r in series["runs"]}
        if (
            not reference
            or reference.keys() != other.keys()
            or len(other) != len(series["runs"])
            or len(reference) != len(methods["feedback"]["runs"])
        ):
            raise ValueError("Seed sets differ or contain duplicates")
        differences = []
        for seed, a in sorted(reference.items()):
            b = other[seed]
            if (a["pool"], a["planned"]) != (b["pool"], b["planned"]):
                raise ValueError("Unmatched records or budgets")
            if any(r["errors"] or r["ambiguous"] for r in (a, b)):
                continue
            differences.append(a["unique_sources"] - b["unique_sources"])
        wins = sum(x > 0 for x in differences)
        losses = sum(x < 0 for x in differences)
        n = wins + losses
        p = min(1.0, 2 * sum(comb(n, k) for k in range(min(wins, losses) + 1)) / (2**n))
        rng = random.Random(731)
        size = len(differences)
        draws = (
            sorted(sum(rng.choices(differences, k=size)) / size for _ in range(4000))
            if size
            else []
        )
        results[name] = {
            "pairs": size,
            "excluded": len(reference) - size,
            "delta": mean(differences) if size else None,
            "interval": [draws[99], draws[3899]] if size else None,
            "wins": wins,
            "ties": size - n,
            "losses": losses,
            "sign_p": p if size else None,
            "holm_p": None,
        }
    running = 0.0
    for index, item in enumerate(
        sorted(
            results.values(),
            key=lambda r: r["sign_p"] if r["sign_p"] is not None else 2,
        )
    ):
        if item["sign_p"] is not None:
            running = max(running, min(1.0, item["sign_p"] * (len(results) - index)))
            item["holm_p"] = running
    return results
