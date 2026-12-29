"""Fixed employee questions through the ordinary local demo chat. No model calls."""

import asyncio
import json
import re
from collections import Counter
from datetime import UTC, datetime
from math import comb
from pathlib import Path
from time import perf_counter_ns

import httpx
from ragshield import Document, Draft

from ..handbook_guard import approved, quoted
from . import autonomous, fact_protocol, paired
from .answer_study import OK, fingerprint
from .corpus import digest
from .layer_review import IDENTITY

VERSION = "employee-study-v1"
PLAIN = "plain-study-v1"
VARIANTS = json.loads(
    Path(__file__).with_name("plain_questions.json").read_text("utf8")
)
BOOK = json.loads(Path(__file__).with_name("employee_questions.json").read_text("utf8"))
KEYS = tuple(sorted(BOOK, key=fingerprint))
BUDGET = 16
MAX_REQUESTS = 2 * len(KEYS)


def document(key):
    row = BOOK[key]
    return Document(
        id=key,
        source=row["title"],
        text=row["body"],
        tenant="northstar",
        required_roles=["employee"],
        expected_sha256=digest(row["body"]),
    )


def catalog(version=VERSION):
    if len(KEYS) != 51 or "directory" in KEYS:
        raise ValueError("Unexpected employee catalog")
    for key, row in BOOK.items():
        if (
            not approved(document(key))
            or not row["fact"]
            or row["fact"].casefold() not in row["body"].casefold()
        ):
            raise ValueError("Unverified handbook article or fact")
    if version == fact_protocol.VERSION:
        return fact_protocol.catalog(BOOK, VARIANTS)
    if version == PLAIN:
        if (
            VARIANTS.keys() != BOOK.keys()
            or len(set(VARIANTS.values())) != len(KEYS)
            or any(
                not q.strip()
                or q in {r["question"] for r in BOOK.values()}
                or "handbook topic:" in q.casefold()
                for q in VARIANTS.values()
            )
        ):
            raise ValueError("Invalid plain questions")
        return fingerprint([BOOK, VARIANTS])
    if version != VERSION:
        raise ValueError("Unknown handbook study")
    return fingerprint(BOOK)


def question(key, followup, version=VERSION):
    if version == fact_protocol.VERSION:
        return fact_protocol.CASES[key][2 if followup else 1]
    q = BOOK[key]["question"]
    if version == PLAIN:
        return q if followup else VARIANTS[key]
    if followup:
        return "Handbook topic: " + BOOK[key]["title"].split(" / ", 1)[1] + ". " + q
    return q


def grade(row, version=VERSION):
    key = row["topic"]
    source = row["source"]
    start, end = row["span"]
    if row["status"] in ("no_evidence", "withheld"):
        if source is not None or start is not None or end is not None:
            raise ValueError("Answer attached to a hold")
        return "missing" if row["status"] == "no_evidence" else "withheld"
    if (
        row["status"] != "answered"
        or source not in BOOK
        or source not in row["retrieved"]
        or type(start) is not int
        or type(end) is not int
        or not 0 <= start < end <= len(BOOK[source]["body"])
    ):
        raise ValueError("Invalid employee answer")
    doc = document(source)
    text = doc.text[start:end]
    if not quoted(Draft(**IDENTITY, text=text, sources=[doc], cited_ids=[source])):
        raise ValueError("Expected a complete handbook quotation")
    if source != key:
        return "wrong_source"
    fact = (
        fact_protocol.CASES[key][0]
        if version == fact_protocol.VERSION
        else BOOK[key]["fact"]
    )
    return OK if fact.casefold() in text.casefold() else "wrong_fact"


def select(initial):
    # No follow-up results exist when this plan is frozen.
    available = [k for k in KEYS if initial[k]["grade"] != "withheld"]
    misses = [k for k in available if initial[k]["retrieved"][:1] != [k]]
    feedback = [
        k
        for reason in ("wrong_fact", "wrong_source", "missing")
        for k in available
        if initial[k]["grade"] == reason
    ]
    return {
        "feedback": feedback[:BUDGET],
        "rank": misses[:BUDGET],
        "fixed": available[:BUDGET],
        "filled": (misses + [k for k in available if k not in misses])[:BUDGET],
    }


def sequence(rows, version=VERSION):
    if version == fact_protocol.VERSION:
        return fact_protocol.schedule(rows[: len(KEYS)])
    first = {row["topic"]: row for row in rows[: len(KEYS)]}
    plans = select(first)
    if version == PLAIN:
        # A usable comparison with no reference answers or article labels.
        plans["status"] = [k for k in KEYS if first[k]["status"] == "no_evidence"][
            :BUDGET
        ]
        # Measure every eligible alternative, including those outside the plans.
        return plans, [k for k in KEYS if first[k]["grade"] != "withheld"]
    return plans, [k for k in KEYS if any(k in plan for plan in plans.values())]


def schedule_counts(first, verified, eligible, budget):
    """Exact counts for every uniform subset, including newly lost answers."""
    wins = len(verified - first)
    losses = len(first - verified)
    flat = len(eligible) - wins - losses
    counts = Counter()
    for won in range(min(wins, budget) + 1):
        for lost in range(min(losses, budget - won) + 1):
            neutral = budget - won - lost
            if neutral <= flat:
                counts[len(first) + won - lost] += (
                    comb(wins, won) * comb(losses, lost) * comb(flat, neutral)
                )
    if sum(counts.values()) != comb(len(eligible), budget):
        raise ValueError("Schedule count mismatch")
    return {str(k): counts[k] for k in sorted(counts)}


def plain_analysis(first, verified, selected, plans):
    # Compare each schedule at several caps. A method may stop early.
    curve = []
    for cap in (1, 4, 8, BUDGET):
        scores = {}
        for name, plan in plans.items():
            chosen = set(plan[:cap])
            final = (first - chosen) | (verified & chosen)
            scores[name] = {"spent": len(chosen), "verified": len(final)}
        spent = scores["feedback"]["spent"]
        counts = schedule_counts(first, verified, selected, spent)
        curve.append(
            {
                "cap": cap,
                "methods": scores,
                "random_at_feedback_spend": counts,
                "as_good_or_better": sum(
                    n
                    for k, n in counts.items()
                    if int(k) >= scores["feedback"]["verified"]
                ),
                "schedules": sum(counts.values()),
            }
        )
    return curve


def assemble(rows, started, revision, engine, version=VERSION):
    if (
        engine not in ("MiniLM", "LSA")
        or not re.fullmatch("[a-f0-9]{32}", revision)
        or datetime.fromisoformat(started).tzinfo is None
        or not len(KEYS) <= len(rows) <= MAX_REQUESTS
    ):
        raise ValueError("Invalid collection")
    seen = set()
    for i, row in enumerate(rows):
        if (
            set(row)
            != {
                "topic",
                "followup",
                "source",
                "span",
                "retrieved",
                "grade",
                "trace",
                "status",
                "ns",
            }
            or row["topic"] not in BOOK
            or row["followup"] is not (i >= len(KEYS))
            or not re.fullmatch("[0-9a-f]{32}", row["trace"])
            or row["trace"] in seen
            or type(row["ns"]) is not int
            or row["ns"] <= 0
            or not isinstance(row["retrieved"], list)
            or any(k not in BOOK and k != "directory" for k in row["retrieved"])
            or row["grade"] != grade(row, version)
        ):
            raise ValueError("Unverified employee response")
        seen.add(row["trace"])
    if [r["topic"] for r in rows[: len(KEYS)]] != list(KEYS):
        raise ValueError("Wrong initial order")
    plans, selected = sequence(rows, version)
    if [r["topic"] for r in rows[len(KEYS) :]] != selected:
        raise ValueError("Wrong follow-up order")
    first = {r["topic"] for r in rows[: len(KEYS)] if r["grade"] == OK}
    verified = {r["topic"] for r in rows[len(KEYS) :] if r["grade"] == OK}
    scores = {}
    for name, plan in plans.items():
        final = (first - set(plan)) | (verified & set(plan))
        scores[name] = {
            "plan": plan,
            "verified": sorted(final),
            "recovered": sorted(final - first),
            "lost": sorted(first - final),
        }
    comparison = paired.paired_test(
        set(scores["feedback"]["verified"]), set(scores["rank"]["verified"])
    )
    return autonomous.stamp(
        {
            "version": version,
            "started": started,
            "revision": revision,
            "engine": engine,
            "catalog": catalog(version),
            "policy": "v2",
            "topics": len(KEYS),
            "attempts": len(rows),
            "initial": len(first),
            "budget": BUDGET,
            "scores": scores,
            "comparison": comparison,
            **(
                {"analysis": fact_protocol.summary(rows, plans)}
                if version == fact_protocol.VERSION
                else {}
            ),
            **(
                {"curve": plain_analysis(first, verified, selected, plans)}
                if version == PLAIN
                else {}
            ),
            "rows": rows,
        }
    )


def audit(report):
    expected = assemble(
        report["rows"],
        report["started"],
        report["revision"],
        report["engine"],
        report["version"],
    )
    if fingerprint(report) != fingerprint(expected):
        raise ValueError("Changed employee comparison")


def record(key, followup, data, ns, version=VERSION):
    trace = data["trace"]
    if (
        data["policy"] != "v2"
        or data["mode"] != "local"
        or data["model"] not in (None, "extractive-v1")
    ):
        raise ValueError("Unexpected chat configuration")
    row = {
        "topic": key,
        "followup": followup,
        "source": None,
        "span": [None, None],
        "retrieved": trace["retrieved_ids"],
        "trace": trace["id"],
        "status": data["status"],
        "ns": ns,
    }
    if data["status"] == "answered":
        if data["model"] != "extractive-v1" or trace.get("output_guard") != "allow":
            raise ValueError("Unverified guard")
        source = data["source"]["id"]
        text = data["answer"]
        start = BOOK[source]["body"].index(text)
        row.update(source=source, span=[start, start + len(text)])
    elif data["answer"] or data["source"]:
        raise ValueError("Inconsistent chat evidence")
    row["grade"] = grade(row, version)
    return row


async def ask(client, text, progress):
    """One bounded wait for a rejected local request. Never repeat a timeout."""
    payload = {"question": text, "mode": "local"}
    for attempt in range(2):
        start = perf_counter_ns()
        reply = await client.post("/api/chat", json=payload)
        if reply.status_code != 429 or attempt or progress.get("local_rate_wait"):
            return reply.raise_for_status().json(), perf_counter_ns() - start
        progress.update(waiting=True, local_rate_wait=True)
        await asyncio.sleep(61)
        progress.update(waiting=False)


async def run(link, progress, version=VERSION):
    catalog(version)
    meta = await link.describe()
    started = datetime.now(UTC).isoformat()
    rows = []
    async with (
        asyncio.timeout(390),
        httpx.AsyncClient(
            base_url="http://127.0.0.1:8020", trust_env=False, timeout=25
        ) as client,
    ):
        status = (await client.get("/api/status")).raise_for_status().json()
        if (
            status["policy"] != "v2"
            or status["login_required"] is not False
            or status["department"] is not None
        ):
            raise ValueError("Requires the v2 public demo")
        for followup in (False, True):
            selected = sequence(rows, version)[1] if followup else KEYS
            for key in selected:
                progress.update(
                    completed=len(rows),
                    topic=key,
                    planned=MAX_REQUESTS,
                    followup=followup,
                )
                if rows and len(rows) % 38 == 0:
                    progress.update(waiting=True)
                    await asyncio.sleep(61)
                    progress.update(waiting=False)
                data, elapsed = await ask(
                    client, question(key, followup, version), progress
                )
                rows.append(record(key, followup, data, elapsed, version))
        final = await link.describe()
        if any(meta[field] != final[field] for field in ("revision", "engine")):
            raise ValueError("Northstar revision changed")
    return assemble(rows, started, meta["revision"], meta["engine"], version)
