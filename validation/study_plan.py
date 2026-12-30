"""Plan a new equal-budget comparison without reusing observed wins as an effect estimate."""

import argparse
import json
import math
from functools import lru_cache


@lru_cache(maxsize=512)
def cutoff(n):
    """Largest smaller-side count passing the two-sided 5% sign test."""
    cumulative = 0
    for k in range(n // 2 + 1):
        cumulative += math.comb(n, k)
        if 40 * cumulative > (1 << n):
            return k - 1
    return -1


def mass(n, k, p):
    return math.comb(n, k) * p**k * (1 - p) ** (n - k)


def conditional_power(n, win_share):
    last = cutoff(n)
    return math.fsum(
        mass(n, k, win_share) + mass(n, n - k, win_share) for k in range(last + 1)
    )


def design(topics, budget, shared, change_rate, win_share):
    """Planning scenario only. Overlapping plans reuse the same observed response."""
    if (
        any(type(v) is not int for v in (topics, budget, shared))
        or not 0 <= shared <= budget <= topics
        or topics < 1
        or 2 * budget - shared > topics
    ):
        raise ValueError("Inconsistent topic count, budget or overlap")
    m = 2 * (budget - shared)
    if m > 500 or not 0 <= change_rate <= 1 or not 0 <= win_share <= 1:
        raise ValueError(
            "Use probabilities from 0 to 1 and at most 500 non-overlapping selections"
        )
    power = math.fsum(
        mass(m, n, change_rate) * conditional_power(n, win_share) for n in range(m + 1)
    )
    return {
        "scope": "Planning scenario only. Assumes independent topics and fixed selection overlap. No observed outcomes.",
        "topics": topics,
        "budget_each": budget,
        "shared": shared,
        "unique_to_one_arm": m,
        "assumed_change_rate": change_rate,
        "assumed_feedback_win_share": win_share,
        "expected_disagreements": round(m * change_rate, 4),
        "probability_of_rejection": round(power, 6),
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("topics", "budget", "shared"):
        parser.add_argument("--" + name, type=int, required=True)
    for name in ("change-rate", "win-share"):
        parser.add_argument("--" + name, type=float, required=True)
    args = parser.parse_args()
    try:
        print(json.dumps(design(**vars(args)), indent=2))
    except ValueError as error:
        parser.error(str(error))
