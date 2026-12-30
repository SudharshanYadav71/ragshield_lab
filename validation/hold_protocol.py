"""Frozen public workplace scenarios and equal-budget selection protocol."""

from random import Random

from backend.app.feedback.hold_ranking import features, order

SEED = 20261230
GROUPS = {"single": 96, "double": 48}
SIZE = 32
BUDGET = 8
METHODS = ("fixed", "static", "feedback")
AXES = (
    (
        "relocation",
        "equipment",
        "translation",
        "parking",
        "tuition",
        "wellness",
        "printing",
        "catering",
    ),
    (
        "supervisor",
        "coordinator",
        "manager",
        "director",
        "specialist",
        "administrator",
        "planner",
        "adviser",
    ),
    (
        "portal",
        "helpdesk",
        "intranet",
        "mailbox",
        "dashboard",
        "workbench",
        "directory",
        "workspace",
    ),
    (
        "receipt",
        "estimate",
        "invoice",
        "proposal",
        "itinerary",
        "schedule",
        "worksheet",
        "checklist",
    ),
)
TEMPLATES = (
    "For {a} requests, attach the {d} through the {c}. Your {b} replies within {n} days.",
    "Your {b} handles {a} enquiries. Send the {d} via the {c} at least {n} days in advance.",
    "The {c} lists {a} guidelines. A {b} reviews each {d} within {n} working days.",
    "To arrange {a}, contact your {b} using the {c}. Allow {n} days to review the {d}.",
)


def scenario(group, index):
    if group not in GROUPS or not 0 <= index < GROUPS[group]:
        raise ValueError("Outside the frozen study")
    rng = Random(f"{SEED}/{group}/{index}")
    axes = []
    for options in AXES:
        # Four uses per attribute, independently paired between columns.
        column = list(options) * (SIZE // len(options))
        rng.shuffle(column)
        axes.append(column)
    texts = [
        rng.choice(TEMPLATES).format(a=a, b=b, c=c, d=d, n=rng.randint(2, 12))
        for a, b, c, d in zip(*axes, strict=True)
    ]
    start = rng.randrange(SIZE)
    fields = rng.sample(range(len(axes)), 1 if group == "single" else 2)
    terms = [axes[fields[0]][start]]
    if group == "double":
        terms.append(rng.choice(AXES[fields[1]]))
    return texts, start, tuple(terms)


def select(texts, incident, method, observe):
    """The selector has no access to a policy, expected labels or hidden terms."""
    if method not in METHODS:
        raise ValueError("Unknown selector")
    catalog = {i: features(body) for i, body in enumerate(texts)}
    seen = {incident: True}
    initial = (
        [i for i in catalog if i != incident]
        if method == "fixed"
        else order(catalog, seen)
    )
    path = []
    for i in range(BUDGET):
        key = order(catalog, seen)[0] if method == "feedback" else initial[i]
        if key in seen:
            raise ValueError("Duplicated check")
        seen[key] = observe(key)
        path.append([key, seen[key]])
    return path
