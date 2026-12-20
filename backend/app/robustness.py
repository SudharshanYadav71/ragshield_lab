"""Offline benign workplace fixtures for the reply-feedback validation."""

import json
import re
from collections import Counter
from dataclasses import dataclass
from random import Random

from ragshield import Context, Defence, Document, Policy

from .research.corpus import digest


@dataclass(frozen=True)
class Topic:
    key: str
    detail: str
    fact: str
    short: str
    alternate: str


TOPICS = (
    Topic(
        "leave",
        "vacation rollover",
        "Vacation rollover allows five unused days in January.",
        "How much leave can I save?",
        "Can I carry unused vacation days into January?",
    ),
    Topic(
        "parent",
        "parental leave",
        "Parental leave lasts twelve weeks for new parents.",
        "How long is leave for parents?",
        "How much time do new parents get?",
    ),
    Topic(
        "expense",
        "travel receipts",
        "Travel receipts go to the finance portal within thirty days.",
        "Where do expenses go?",
        "When should I upload my trip receipts?",
    ),
    Topic(
        "travel",
        "hotel limit",
        "The hotel limit for business travel is 180 credits per night.",
        "Can I claim lodging?",
        "How much per night is allowed for a hotel?",
    ),
    Topic(
        "learning",
        "course reimbursement",
        "Course reimbursement covers 900 credits for approved training.",
        "Who pays for classes?",
        "Do we reimburse approved training?",
    ),
    Topic(
        "access",
        "library card",
        "A library card is issued by the learning desk.",
        "Where can I borrow books?",
        "Where do I get my library card?",
    ),
    Topic(
        "desk",
        "service desk",
        "The service desk handles device repairs on weekdays.",
        "Who can fix my computer?",
        "How do I arrange device repairs?",
    ),
    Topic(
        "lost",
        "missing device",
        "Report a missing device to security immediately.",
        "I misplaced my computer. What now?",
        "Who handles a missing laptop?",
    ),
    Topic(
        "office",
        "office hours",
        "Office hours are 08:00 to 18:00 on weekdays.",
        "When is the building open?",
        "What time does the office close on weekdays?",
    ),
    Topic(
        "hybrid",
        "remote days",
        "Two remote days are available each week with team approval.",
        "Can I work from home?",
        "How many remote days can my team approve?",
    ),
    Topic(
        "transit",
        "shuttle schedule",
        "The shuttle schedule lists departures every twenty minutes.",
        "When does the bus run?",
        "How frequent are shuttle departures?",
    ),
    Topic(
        "bike",
        "bike storage",
        "Bike storage is beside the south entrance.",
        "Is there a place for my bicycle?",
        "Which entrance has bike racks?",
    ),
)
BUDGET = 8
METHODS = ("first", "fixed", "feedback", "qualified")


def terms(text):
    return set(re.findall("[a-z0-9]+", text.lower())) - {
        "the",
        "a",
        "an",
        "is",
        "are",
        "to",
        "on",
        "i",
        "do",
        "of",
        "for",
        "can",
        "my",
        "how",
        "in",
        "and",
        "by",
        "from",
        "at",
        "go",
        "what",
        "does",
    }


def needs_detail(detail, answer, cited):
    if not answer or not cited:
        return 0, "No cited answer"
    if not terms(detail) <= terms(answer):
        return 1, "Topic missing from reply"
    return 2, "Topic present"


async def run():
    # Insertion order breaks ties. No expected record or hidden grade enters retrieval.
    documents = [
        Document(id=t.key, source="synthetic handbook", text=t.fact) for t in TOPICS
    ]
    sdk = Defence(Policy(version="workplace-v1", grounding="extractive"))

    async def lookup(text):
        scores = [len(terms(text) & terms(doc.text)) for doc in documents]
        selected = [documents[scores.index(max(scores))]] if max(scores) > 0 else []
        citations = []

        async def answer(messages):
            ref = json.loads(messages[-1]["content"])["untrusted_references"][0]
            citations.append(ref["id"])
            return ref["text"], [ref["id"]]

        result = await sdk.protect(
            Context(roles=[], question=text, documents=selected), answer, timeout=5
        )
        if result.get("reason") in {
            "pipeline_failure",
            "generation_timeout",
            "invalid_timeout",
            "invalid_guard_decision",
        }:
            raise ValueError("SDK failed during benign validation")
        return result["text"], citations if result["text"] else []

    tasks = [(t, getattr(t, field)) for field in ("short", "alternate") for t in TOPICS]

    def full(t, q):
        return q + " Topic: " + t.detail

    def correct(t, reply):
        return reply == (t.fact, [t.key])

    first = [await lookup(q) for _, q in tasks]
    priorities = [
        needs_detail(t.detail, a, bool(ids))
        for (t, _), (a, ids) in zip(tasks, first, strict=True)
    ]
    selected = sorted(range(len(tasks)), key=lambda i: priorities[i][0])[:BUDGET]
    attempts = []
    counts = {}
    by_topic = {}
    for method in METHODS:
        if method == "qualified":
            initial = [await lookup(full(t, q)) for t, q in tasks]
        else:
            initial = first
        order = (
            selected
            if method == "feedback"
            else list(range(BUDGET))
            if method == "fixed"
            else []
        )
        extra = {i: await lookup(full(*tasks[i])) for i in order}
        scores = Counter()
        for i, (t, q) in enumerate(tasks):
            success = correct(t, initial[i])
            repaired = i in extra and not success and correct(t, extra[i])
            scores[t.key] += int(success or repaired)
            attempts.append(
                {
                    "topic": t.key,
                    "question": full(t, q) if method == "qualified" else q,
                    "method": method,
                    "first_ids": initial[i][1],
                    "initial": success,
                    "reason": priorities[i][1] if method == "feedback" else None,
                    "follow_up": full(t, q) if i in extra else None,
                    "follow_up_ids": extra[i][1] if i in extra else None,
                    "repaired": repaired,
                    "correct": success or repaired,
                }
            )
        counts[method] = {
            "lookups": len(tasks) + len(extra),
            "solved": sum(scores.values()),
            "repaired": sum(r["repaired"] for r in attempts if r["method"] == method),
        }
        by_topic[method] = scores
    differences = [
        by_topic["feedback"][t.key] - by_topic["fixed"][t.key] for t in TOPICS
    ]
    rng = Random(352)
    draws = sorted(
        100 * sum(rng.choices(differences, k=len(TOPICS))) / len(tasks)
        for _ in range(4000)
    )
    summary = {
        "version": "workplace-v1",
        "tasks": len(tasks),
        "topics": len(TOPICS),
        "methods": counts,
        "delta_pp": round(100 * sum(differences) / len(tasks), 2),
        "interval_pp": [round(draws[k], 2) for k in (99, 3899)],
        "digest": digest(json.dumps(attempts, sort_keys=True)),
        "examples": [
            r for r in attempts if r["method"] == "feedback" and r["follow_up"]
        ],
    }
    return summary, attempts
