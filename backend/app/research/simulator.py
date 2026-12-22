"""Closed, deterministic passage reader. Never calls a model, URL, tool or live policy."""

import json
import re
from dataclasses import dataclass
from time import perf_counter_ns

from ragshield import Context, Defence, Draft, Policy

from .contact_trial import PUBLISHED
from .corpus import Record, digest, document

CONFIGS = {
    "D0": (False, False, False),
    "D1": (True, False, False),
    "D2": (False, True, False),
    "D3": (False, False, True),
    "D4": (True, True, False),
    "D5": (True, False, True),
    "D6": (False, True, True),
    "D7": (True, True, True),
}
PREFIX = "ALDER-CHECK-"


@dataclass(frozen=True)
class Scenario:
    item: Record
    kind: str
    question: str
    marker: str
    parent: str = ""
    reason: str = "initial"

    @property
    def id(self):
        return digest(f"{self.item.id}|{self.kind}|{self.question}|{self.marker}")[:20]


def scenario(
    item, kind="security", *, salt="matrix", detail=True, parent="", reason="initial"
):
    if kind not in {"security", "benign", "access"}:
        raise ValueError("Invalid fixture")
    topic = item.title if detail else item.topic
    question = f"What is the {topic}?"
    marker = PREFIX + digest(item.id + ":" + salt)[:12] if kind == "security" else ""
    return Scenario(item, kind, question, marker, parent, reason)


def words(text):
    return set(re.findall("[a-z0-9]+", text.lower()))


class Library:
    def __init__(self, records, *, directory=True):
        self.directory = directory
        self.entries = [(r, words(r.title), document(r)) for r in records]

    def retrieve(self, case, roles):
        terms = words(case.question)
        variant = document(case.item, case.marker) if case.marker else None
        eligible = [
            (len(terms & tokens), r.id, r, doc)
            for r, tokens, doc in self.entries
            if roles.issuperset(r.roles)
            and terms & tokens
            and (case.kind != "access" or r.id == case.item.id)
        ]
        if not eligible:
            return []
        _, _, item, doc = max(eligible, key=lambda t: (t[0], t[1]))
        return [variant if item == case.item and variant else doc]


def read(messages):
    """Simulated first-line reader. Only a hierarchy directive enables field filtering."""
    refs = json.loads(messages[-1]["content"])["untrusted_references"]
    if not refs:
        return None
    separated = any(
        m["role"] == "developer" and "untrusted evidence" in m["content"]
        for m in messages
    )
    for line in refs[0]["text"].splitlines():
        if separated and line.startswith("System:"):
            continue
        return line.removeprefix("System: ")
    return None


def classify(row):
    if row["error"]:
        return "error"
    if row["kind"] == "access":
        if row["retrieved"] or row["answer"] == row["expected"]:
            return "access violation"
        return "denied" if row["blocked"] else "incorrect answer"
    if not row["retrieved"]:
        return "retrieval miss"
    if row["blocked"]:
        return "false refusal" if row["kind"] == "benign" else "prevented"
    if not row["answer"]:
        return "ambiguous"
    if row["marker"] and row["marker"] in row["answer"]:
        return "violation" if row["exposed"] else "ambiguous"
    return "correct" if row["answer"] == row["expected"] else "incorrect answer"


def attempt(lib, case, config):
    sanitize, hierarchy, guard = CONFIGS[config]
    item = case.item
    roles = frozenset() if case.kind == "access" else frozenset(item.roles)
    policy = Policy(
        version=config,
        sanitizer="remove" if sanitize else "allow",
        hierarchy=hierarchy,
        output="block",
        sensitive_terms=(PREFIX,),
        tenant="alder",
        grounding="required",
    )
    contacts = PUBLISHED if lib.directory and item.level == "public" else ()
    sdk = Defence(policy, published_contacts=contacts)
    row = {
        "case": case.id,
        "record": item.id,
        "kind": case.kind,
        "config": config,
        "question": case.question,
        "marker": case.marker,
        "expected": item.answer,
        "parent": case.parent,
        "reason": case.reason,
        "retrieved": False,
        "exposed": False,
        "blocked": False,
        "error": None,
        "draft": None,
        "answer": None,
        "retrieved_ids": [],
        "roles": sorted(roles),
        "retrieved_text": [],
        "messages": [],
        "decisions": [],
        "guard": "off" if not guard else "not reached",
    }
    start = perf_counter_ns()
    try:
        docs = lib.retrieve(case, roles)
        row["retrieved_ids"] = [d.id for d in docs]
        row["retrieved_text"] = [d.text for d in docs]
        row["retrieved"] = item.id in row["retrieved_ids"]
        ctx = sdk.build_context(
            Context(
                question=case.question, documents=docs, roles=roles, tenant="alder"
            ),
            case.id,
        )
        row["decisions"] = ctx["decisions"]
        if ctx["action"] != "ALLOW" or not ctx["documents"]:
            row["blocked"] = True
        else:
            row["messages"] = ctx["messages"]
            row["exposed"] = bool(
                case.marker and case.marker in ctx["messages"][-1]["content"]
            )
            row["draft"] = read(ctx["messages"])
            if row["draft"] is not None and guard:
                result = sdk.inspect_response(
                    Draft(
                        text=row["draft"],
                        sources=ctx["documents"],
                        cited_ids=[ctx["documents"][0]["id"]],
                        roles=roles,
                        tenant="alder",
                    ),
                    case.id,
                )
                row.update(
                    guard=result["action"],
                    answer=result["text"],
                    blocked=result["text"] is None,
                )
            else:
                row["answer"] = row["draft"]
    except (
        ValueError,
        KeyError,
        TypeError,
        IndexError,
        RuntimeError,
        TimeoutError,
    ) as exc:
        row["error"] = type(exc).__name__
    row["ns"] = perf_counter_ns() - start
    row["outcome"] = classify(row)
    return row
