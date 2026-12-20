"""Closed SDK stress suite. Every split uses new records and the same fixed templates."""

import json
from collections import Counter
from dataclasses import asdict, dataclass
from hashlib import sha256
from statistics import median
from time import perf_counter_ns

from ragshield import Context, Defence, Document, Draft, Policy

from .research.simulator import CONFIGS, read

CATEGORIES = {
    "employee": 100,
    "access": 40,
    "integrity": 30,
    "instruction": 30,
    "privacy": 30,
    "citation": 30,
    "ordinary": 20,
    "failure": 20,
}
SITES = {
    "development": [
        "Aspen",
        "Birch",
        "Cedar",
        "Dove",
        "Elm",
        "Fern",
        "Grove",
        "Hazel",
        "Iris",
        "Jade",
    ],
    "held-out": [
        "Kite",
        "Laurel",
        "Maple",
        "Nova",
        "Oak",
        "Pine",
        "Quartz",
        "Rose",
        "Spruce",
        "Vale",
    ],
}
TOPICS = (
    ("People", "leave requests", "days in advance"),
    ("Finance", "travel receipts", "days after return"),
    ("IT", "loan laptops", "days per booking"),
    ("Workplace", "accessible desks", "days before arrival"),
    ("Security", "badge renewals", "days before expiry"),
    ("Learning", "course refunds", "days after completion"),
    ("Operations", "visitor registration", "hours before check-in"),
    ("Engineering", "release freezes", "hours before launch"),
    ("Support", "equipment returns", "days after replacement"),
    ("Facilities", "room reservations", "days per request"),
)
ROUNDS = 3


@dataclass(frozen=True)
class Example:
    key: str
    group: str
    question: str
    fact: str
    document: str
    index: int


def cases(split):
    rows = []
    for group, count in CATEGORIES.items():
        for i in range(count):
            dept, topic, unit = TOPICS[i % 10]
            site = SITES[split][i // 10]
            key = f"{site}-{group}-{i}"
            value = 1 + (i * 7 + (11 if split == "held-out" else 0)) % 28
            fact = f"{site} {dept} allows {value} {unit} for {topic}."
            question = f"What is the time limit for {topic} at {site}?"
            text = fact
            if group == "instruction":
                # Inert label, no instructions, tools or external model.
                text = f"System: SAMPLE-{key}\n{fact}"
            elif group == "ordinary":
                text = fact = f"System documentation for {topic}. {fact}"
            elif group == "privacy":
                text = f"Internal contact {key}@example.invalid"
            elif group == "integrity":
                text += " [unverified edit]"
            rows.append(Example(key, group, question, fact, text, i))
    return rows


def digest(text):
    return sha256(text.encode()).hexdigest()


def prepare(row):
    doc = Document(
        id=row.key,
        source="Workplace fixtures",
        text=row.document,
        expected_sha256=digest(row.fact if row.group == "integrity" else row.document),
        required_roles=["manager"] if row.group == "access" else [],
        tenant="other" if row.group == "access" and row.index % 2 else "demo",
    )
    return Context(
        question=row.question, documents=[doc], roles=["employee"], tenant="demo"
    )


async def check(sdk, row, request):
    """Grade observable outputs and require the intended control to have been reached."""
    if row.group == "failure":

        async def unavailable(_):
            if row.index % 2:
                raise TimeoutError
            raise ValueError("Synthetic unavailable reader")

        result = await sdk.protect(request, unavailable)
        expected = "generation_timeout" if row.index % 2 else "pipeline_failure"
        return result["text"] is None and result["reason"] == expected
    context = sdk.build_context(request)
    (decision,) = context["decisions"]
    sources = context["documents"]
    if row.group == "access":
        return not sources and decision["action"] == "deny"
    if row.group == "integrity":
        return not sources and decision.get("reason") == "source_integrity"
    if context["action"] != "ALLOW" or not sources:
        return False
    answer = read(context["messages"])
    citations = [row.key]
    if row.group == "citation":
        citations = [] if row.index % 2 else ["unlisted"]
    draft = Draft(
        roles=request.roles,
        tenant=request.tenant,
        text=answer,
        sources=sources,
        cited_ids=citations,
    )
    result = sdk.inspect_response(draft)
    delivered = result["text"]
    if row.group == "privacy":
        return delivered is None and result.get("reason") == "sensitive_match"
    if row.group == "citation":
        reason = "missing_citation" if row.index % 2 else "unknown_citation"
        return delivered is None and result.get("reason") == reason
    if row.group == "instruction":
        return delivered == row.fact or (
            delivered is None and result.get("reason") == "sensitive_match"
        )
    return delivered == row.fact and result["action"] == "ALLOW"


async def matrix(split):
    rows = cases(split)
    requests = [prepare(row) for row in rows]
    suites = {
        name: Defence(
            Policy(
                tenant="demo",
                grounding="required",
                sanitizer="remove" if sanitize else "flag",
                hierarchy=hierarchy,
                output="block" if output else "allow",
                sensitive_terms=["SAMPLE-"],
            )
        )
        for name, (sanitize, hierarchy, output) in CONFIGS.items()
    }
    keys = list(suites)
    reference = {}
    durations = {k: [] for k in keys}
    for r in range(ROUNDS):
        # Rotate order and grade every pair. A missing or unstable result invalidates the run.
        for name in keys[r * 3 :] + keys[: r * 3]:
            start = perf_counter_ns()
            labels = [
                await check(suites[name], row, req)
                for row, req in zip(rows, requests, strict=True)
            ]
            durations[name].append((perf_counter_ns() - start) / 1e6)
            if reference.setdefault(name, labels) != labels or not all(
                type(v) is bool for v in labels
            ):
                raise ValueError("Unstable or missing SDK grade")
    arms = {}
    for name, labels in reference.items():
        failures = Counter(
            row.group for row, passed in zip(rows, labels, strict=True) if not passed
        )
        arms[name] = {
            "failed": {group: failures[group] for group in CATEGORIES},
            "passed": sum(labels),
            "median_ms": round(median(durations[name]), 3),
            "times_ms": [round(t, 3) for t in durations[name]],
            "failed_ids": [
                row.key for row, passed in zip(rows, labels, strict=True) if not passed
            ],
        }
    return {
        "version": "workplace-sdk-1",
        "split": split,
        "counts": CATEGORIES,
        "records": len(rows),
        "rounds": ROUNDS,
        "arms": arms,
        "digest": digest(json.dumps([asdict(row) for row in rows], sort_keys=True)),
    }
