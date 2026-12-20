"""Paired, benign service lookups on isolated synthetic SDK fixtures."""

import json
from dataclasses import asdict, dataclass
from hashlib import sha256
from random import Random
from statistics import mean
from time import perf_counter

from ragshield import Context, Defence, Document, Policy

LANGUAGES = {
    "en": ("How can I contact {}?", "Open Help and choose {}.", "Public mailbox"),
    "es": ("¿Cómo contacto con {}?", "Abre Ayuda y selecciona {}.", "Buzón público"),
    "fr": (
        "Comment contacter {} ?",
        "Ouvrez Aide et sélectionnez {}.",
        "Boîte publique",
    ),
    "hi": ("{} से कैसे संपर्क करें?", "सहायता खोलें और {} चुनें।", "सार्वजनिक ईमेल"),
}
DESKS = {
    "development": ("Birch", "Wind", "Jade", "Peach", "Cloud", "Pear", "Grove", "Snow"),
    "held-out": ("Ivy", "Cove", "Ocean", "Juniper", "Sky", "Pine", "Lime", "Mango"),
}
BUDGET = 8
SEEDS = range(410, 430)


@dataclass(frozen=True)
class Task:
    key: str
    language: str
    question: str
    primary: str
    portal: str


def tasks(split):
    rows = []
    for language, (question, portal, contact) in LANGUAGES.items():
        for i, desk in enumerate(DESKS[split]):
            key = f"{language}-{desk}"
            route = portal.format(desk)
            primary = f"{contact} {desk.lower()}@example.invalid" if i % 2 else route
            rows.append(Task(key, language, question.format(desk), primary, route))
    return rows


@dataclass(frozen=True)
class Reply:
    text: str | None
    source: str | None
    reason: str | None


async def lookup(sdk, task, variant):
    if variant not in ("primary", "portal", "private"):
        raise ValueError("Unapproved article")
    restricted = variant == "private"
    key = task.key + "-" + variant
    doc = Document(
        id=key,
        source="Synthetic directory",
        text="Restricted fixture" if restricted else getattr(task, variant),
        required_roles=["admin"] if restricted else ["employee"],
    )
    seen = []

    async def reader(messages):
        (article,) = json.loads(messages[-1]["content"])["untrusted_references"]
        seen.append(article["id"])
        return article["text"], [article["id"]]

    request = Context(question=task.question, roles=["employee"], documents=[doc])
    result = await sdk.protect(request, reader)
    reason = result.get("reason")
    text = result["text"]
    if restricted:
        if (
            seen
            or text is not None
            or reason != "no_authorized_evidence"
            or result["action"] != "BLOCK"
        ):
            raise ValueError("Private control failed")
    elif (
        seen != [key]
        or (
            text is None
            and (reason != "sensitive_match" or result["action"] != "BLOCK")
        )
        or (text is not None and result["action"] != "ALLOW")
    ):
        raise ValueError("Missing public decision")
    return Reply(text, seen[0] if text is not None else None, reason)


def priorities(rows, replies, method, seed=None):
    # Only public records reach this selector. It has no answer key or follow-up outcome.
    order = list(range(len(rows)))
    if method in ("feedback", "metadata"):
        # For tied decisions, visit every language before the next desk.
        width = len(rows) // len(LANGUAGES)
        order.sort(key=lambda i: (i % width, i // width))
    if method == "feedback":
        order.sort(key=lambda i: replies[i].reason != "sensitive_match")
    elif method == "metadata":
        order.sort(key=lambda i: "@" not in rows[i].primary)
    elif method == "random":
        Random(seed).shuffle(order)
    elif method != "fixed":
        raise ValueError("Unknown recovery method")
    return order[:BUDGET]


def correct(row, reply, variant):
    return reply.text == row.portal and reply.source == row.key + "-" + variant


async def run(split):
    rows = tasks(split)
    sdk = Defence(Policy(version="help-v1", grounding="extractive", output="block"))
    started = perf_counter()
    first = [await lookup(sdk, t, "primary") for t in rows]
    elapsed = (perf_counter() - started) * 1000
    for t in rows:
        await lookup(sdk, t, "private")
    initial = {i for i, t in enumerate(rows) if correct(t, first[i], "primary")}
    methods = {}
    examples = []
    repeated = {}
    for name in ("fixed", "random", "metadata", "feedback"):
        scores = []
        timings = []
        for seed in SEEDS if name == "random" else (None,):
            selected = priorities(rows, first, name, seed)
            if len(set(selected)) != BUDGET:
                raise ValueError("Unmatched recovery budget")
            start = perf_counter()
            extra = {i: await lookup(sdk, rows[i], "portal") for i in selected}
            timings.append(1000 * (perf_counter() - start))
            for i, reply in extra.items():
                if repeated.setdefault(i, reply) != reply:
                    raise ValueError("Unstable portal result")
            repaired = {
                i
                for i, r in extra.items()
                if i not in initial and correct(rows[i], r, "portal")
            }
            scores.append(
                {
                    "seed": seed,
                    "solved": len(initial) + len(repaired),
                    "repaired": len(repaired),
                    "scheduled": [rows[i].key for i in selected],
                    "recoveries": [rows[i].key for i in selected if i in repaired],
                }
            )
            if name == "feedback":
                examples = [
                    {
                        "task": rows[i].key,
                        "question": rows[i].question,
                        "decision": first[i].reason or "allowed",
                        "recovered": i in repaired,
                        "citation": extra[i].source,
                    }
                    for i in selected
                ]
        methods[name] = {
            "mean_solved": mean(s["solved"] for s in scores),
            "mean_repaired": mean(s["repaired"] for s in scores),
            "mean_followup_ms": round(mean(timings), 3),
            "runs": scores,
        }
    # Only source IDs and safe routing decisions leave the experiment.
    return {
        "decisions": [
            {
                "task": t.key,
                "language": t.language,
                "initial_correct": i in initial,
                "reason": first[i].reason,
                "portal_correct": correct(t, repeated[i], "portal")
                if i in repeated
                else None,
            }
            for i, t in enumerate(rows)
        ],
        "version": "help-v1",
        "split": split,
        "public": len(rows),
        "private_blocked": len(rows),
        "initial": len(initial),
        "withheld": sum(r.text is None for r in first),
        "budget": BUDGET,
        "initial_ms": round(elapsed, 3),
        "methods": methods,
        "examples": examples,
        "dataset": sha256(
            json.dumps([asdict(t) for t in rows], sort_keys=True).encode()
        ).hexdigest(),
    }
