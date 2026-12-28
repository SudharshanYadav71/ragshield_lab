"""Bounded local regression generator for linked chat evidence and lifecycle."""

from ragshield import Context, Defence, Draft

from ..handbook_guard import ChatEvidence, enforce
from .answer_study import fingerprint
from .layer_review import IDENTITY, articles
from .receipts import CARDS, source


def select(observations):
    """Choose fixed defensive properties from the separate calibration results."""
    checks = ["matched"]
    if any(row["different_article"] for row in observations):
        checks.extend(["different_article", "changed_roles", "changed_policy"])
    if any(row["repeated"] for row in observations):
        checks.extend(["repeated", "expired", "no_context"])
    if any(not row["matched"] for row in observations):
        checks.append("full_article")
    return checks


def trial(policy, article, other, case):
    # Every trial has its own isolated state and constant synthetic clock.
    sdk = Defence(policy)
    now = [0]
    ledger = ChatEvidence(clock=lambda: now[0])
    question = Context(
        **IDENTITY, question="Which handbook guidance applies?", documents=[article]
    )
    context = sdk.build_context(question, "local")
    if case != "no_context":
        start = ledger.check(
            "build_context", question, context, policy, "ordinary", "test"
        )
        if start["action"] != "ALLOW" or not start["documents"]:
            raise ValueError("Missing approved handbook context")
    doc = other if case == "different_article" else article
    reply = Draft(
        **IDENTITY,
        sources=[doc],
        cited_ids=[doc.id],
        text=doc.text
        if case == "full_article"
        else doc.text.split(". ")[0].rstrip(".") + ".",
    )
    if case == "changed_roles":
        reply = reply.model_copy(update={"roles": frozenset({"employee", "fixture"})})
    if case == "changed_policy":
        policy = policy.model_copy(update={"version": policy.version + "-next"})
        sdk = Defence(policy)
    if case == "expired":
        now[0] = 91
    result = sdk.inspect_response(reply, "local")
    original = enforce("inspect_response", reply, result)

    def inspect():
        return ledger.check(
            "inspect_response", reply, result, policy, "ordinary", "test"
        )

    if case == "repeated" and inspect()["action"] != "ALLOW":
        raise ValueError("No first release in repeat control")
    updated = inspect()
    if updated["action"] == "BLOCK" and updated["text"] is not None:
        raise ValueError("Blocked answer returned text")
    return original["action"] == "ALLOW", updated["action"] == "ALLOW"


def run(policy):
    selection = {}
    keys = list(CARDS)
    for index, key in enumerate(keys):
        selection[key] = {
            case: trial(
                policy, source(key), source(keys[(index + 1) % len(keys)]), case
            )[0]
            for case in ("matched", "different_article", "repeated")
        }
    checks = select(selection.values())
    # Reproducible topic pairing, disjoint from calibration. Each article is one unit.
    topics = {doc.id: doc for doc in articles() if doc.id not in CARDS}
    cells = {}
    for key, article in topics.items():
        alternatives = sorted(
            (k for k in topics if k != key),
            key=lambda k: fingerprint(["binding-v1", key, k]),
        )
        row = {}
        for case in checks:
            prior, current = trial(policy, article, topics[alternatives[0]], case)
            row[case] = {"prior": prior, "bound": current}
        cells[key] = {"other": alternatives[0], "checks": row}
    summaries = {
        case: {
            "expected_allow": case in ("matched", "full_article"),
            **{
                arm: sum(row["checks"][case][arm] for row in cells.values())
                for arm in ("prior", "bound")
            },
        }
        for case in checks
    }
    return {
        "version": "chat-binding-v1",
        "selection": selection,
        "checks": checks,
        "topics": len(cells),
        "cases": len(checks) * len(cells),
        "cells": cells,
        "summary": summaries,
        "wrong_releases": sum(
            s["bound"] for s in summaries.values() if not s["expected_allow"]
        ),
        "valid_held": sum(
            len(cells) - s["bound"] for s in summaries.values() if s["expected_allow"]
        ),
    }
