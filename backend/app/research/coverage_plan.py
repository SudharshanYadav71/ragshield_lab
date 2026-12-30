"""Frozen synthetic configuration families and budgeted audit schedules."""

from random import Random

VERSION = "sdk-coverage-v1"
SEED = 720261230
GROUPS = ("shared", "independent")
METHODS = ("fixed", "random", "once", "feedback")
LAYERS = ("label_removed", "hierarchy_present", "uncited_held")
N = 32
TEAMS = 4
COPIES = 4
BUDGET = 8
SIZE = TEAMS * COPIES


def bit(rng):
    return int(rng.random() >= 0.25)


def settings(group, index):
    """Private to the evaluator. Each component is missing with probability 1/4."""
    if group not in GROUPS or not 0 <= index < N:
        raise ValueError("Outside the audit plan")
    rng = Random(f"{SEED}/settings/{group}/{index}")
    bases = [[bit(rng) for _ in LAYERS] for _ in range(TEAMS)]
    return [
        "".join(
            str(v if group == "shared" and rng.random() < 0.8 else bit(rng))
            for v in bases[i % TEAMS]
        )
        for i in range(SIZE)
    ]


def priority(history):
    """Prefer siblings with more observed gaps, averaging across checked copies."""
    scores = []
    for team in range(TEAMS):
        gaps = [len(v) for k, v in history.items() if k % TEAMS == team]
        scores.append(sum(gaps) / len(gaps))
    return sorted(
        (i for i in range(SIZE) if i not in history),
        key=lambda i: -scores[i % TEAMS],
    )


def schedule(method, index, observe):
    """Only previous observable SDK checks and public team membership are visible."""
    if method not in METHODS:
        raise ValueError("Unknown schedule")
    seen = {i: observe(i) for i in range(TEAMS)}
    choices = list(range(TEAMS, SIZE))
    if method == "random":
        Random(f"{SEED}/order/{index}").shuffle(choices)
    if method == "once":
        choices = priority(seen)
    for offset in range(BUDGET - TEAMS):
        key = priority(seen)[0] if method == "feedback" else choices[offset]
        if key in seen:
            raise ValueError("Duplicate audit")
        seen[key] = observe(key)
    return seen
