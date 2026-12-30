"""Bounded two-detail comparisons on public Northstar handbook topics."""

import argparse
import asyncio
import json
import re
from datetime import UTC, datetime
from pathlib import Path

import httpx

from backend.app.northstar import Northstar
from backend.app.research import employee_study as book
from backend.app.research import fact_protocol
from backend.app.research.answer_study import fingerprint
from backend.app.research.autonomous import stamp
from backend.app.research.paired import paired_test
from validation.paired import check_sources

VERSION = "two-details-v1"
TOPICS = book.KEYS
LIMIT = 12
STOP = {
    "are",
    "can",
    "did",
    "does",
    "for",
    "from",
    "have",
    "how",
    "into",
    "many",
    "much",
    "our",
    "should",
    "that",
    "the",
    "their",
    "then",
    "this",
    "what",
    "when",
    "where",
    "which",
    "who",
    "will",
    "with",
    "your",
}


def questions(key, second=False):
    a = book.BOOK[key]["question"] if second else book.VARIANTS[key]
    b = fact_protocol.CASES[key][2 if second else 1]
    return (a, b) if TOPICS.index(key) % 2 == 0 else (b, a)


def catalog():
    base = book.catalog(book.PLAIN)
    extra = book.catalog(fact_protocol.VERSION)
    return fingerprint([VERSION, base, extra, LIMIT, sorted(STOP)])


def words(text):
    return {
        w.removesuffix("s")
        for w in re.findall("[a-z]{3,}", text.lower())
        if w not in STOP
    }


def coverage(pair, text):
    terms = words(text)
    return tuple(len(w & terms) / max(1, len(w)) for w in map(words, pair))


def answer(row, preview=False):
    if row["source"] is None:
        return ""
    a, b = row["span"]
    text = book.BOOK[row["source"]]["body"][a:b]
    return re.split(r"(?<=[.!?])\s+", text, 1)[0] if preview else text


def complete(row, preview=False):
    key = row["topic"]
    text = answer(row, preview).casefold()
    return row["source"] == key and all(
        f.casefold() in text
        for f in (book.BOOK[key]["fact"], fact_protocol.CASES[key][0])
    )


def clarify(key, row):
    # No returned content or employee text is interpolated into a request.
    a, b = coverage(questions(key), answer(row))
    left, right = questions(key, True)
    if b < a:
        left, right = right, left
    return f"{left} Also, {right[0].lower()}{right[1:]}"


def metric(pair, passage):
    # The two primary selectors see only question words and their own evidence.
    return (bool(passage), min(coverage(pair, passage)))


def choose(first, preview):
    keys = [k for k in TOPICS if first[k]["status"] != "withheld"]

    def rank(k):
        ids = first[k]["retrieved"]
        return metric(questions(k), book.BOOK[ids[0]]["body"] if ids else "")

    def feedback(k):
        return metric(questions(k), answer(first[k], preview))

    return {
        "feedback": sorted(keys, key=feedback)[:LIMIT],
        "retrieval": sorted(keys, key=rank)[:LIMIT],
        "fixed": keys[:LIMIT],
        "reference": sorted(keys, key=lambda k: complete(first[k], preview))[:LIMIT],
    }


def plan(first):
    arms = {view: choose(first, view == "preview") for view in ("full", "preview")}
    required = {
        x
        for choices in arms.values()
        for selected in choices.values()
        for x in selected
    }
    prompts = {k: clarify(k, first[k]) for k in TOPICS if k in required}
    return arms, prompts


def summarize(first, second, arms, preview):
    initial = {k for k, r in first.items() if complete(r, preview)}
    resolved = {k for k, r in second.items() if complete(r)}
    outcomes = {}
    metrics = {}
    for name, keys in arms.items():
        final = (initial - set(keys)) | (resolved & set(keys))
        outcomes[name] = final
        metrics[name] = {
            "correct": len(final),
            "calls": len(keys),
            "gains": sorted(final - initial),
            "losses": sorted(initial - final),
        }
    return {
        "initial": len(initial),
        "methods": metrics,
        "shared": len(set(arms["feedback"]) & set(arms["retrieval"])),
        "paired": paired_test(outcomes["feedback"], outcomes["retrieval"]),
    }


def verify_range(source, span, proof):
    if (
        not isinstance(proof, dict)
        or set(proof) != {"article", "first", "last"}
        or proof["article"] != source
        or source not in book.BOOK
        or type(proof["first"]) is not int
        or type(proof["last"]) is not int
    ):
        raise ValueError("Expected an approved citation range")
    body = book.BOOK[source]["body"]
    parts = list(re.finditer(r"\S.*?(?:[.!?](?=\s|$)|$)", body))
    i, j = proof["first"], proof["last"]
    if not 1 <= i <= j <= len(parts) or span != [
        parts[i - 1].start(),
        parts[j - 1].end(),
    ]:
        raise ValueError("Quote and sentence range differ")


def check_rows(rows, questions_by_key, seen, again):
    if not isinstance(rows, dict) or set(rows) != set(questions_by_key):
        raise ValueError("Different questions from the planned topics")
    for k, r in rows.items():
        if (
            set(r)
            != {
                "topic",
                "trace",
                "followup",
                "status",
                "grade",
                "ns",
                "source",
                "span",
                "retrieved",
                "range",
                "question_id",
                "guard",
                "pipeline",
            }
            or r["topic"] != k
            or r["followup"] is not again
            or r["question_id"] != fingerprint(questions_by_key[k])
            or not re.fullmatch("[0-9a-f]{32}", r["trace"])
            or r["trace"] in seen
            or type(r["ns"]) is not int
            or r["ns"] <= 0
            or not isinstance(r["retrieved"], list)
            or not set(r["retrieved"]) <= book.BOOK.keys()
            or r["grade"] != book.grade(r)
        ):
            raise ValueError("Invalid or repeated answer")
        if r["status"] == "answered":
            verify_range(r["source"], r["span"], r["range"])
            if r["guard"] != "allow" or r["pipeline"] != "approved_answer":
                raise ValueError("Missing final approval")
        elif r["range"] is not None or r["guard"] == "allow":
            raise ValueError("Unexpected release")
        seen.add(r["trace"])


def initial():
    return {k: " ".join(questions(k)) for k in TOPICS}


def freeze(first, revision, started):
    choices, prompts = plan(first)
    return stamp(
        {
            "version": VERSION,
            "catalog": catalog(),
            "revision": revision,
            "started": started,
            "first": first,
            "choices": choices,
            "followups": {k: fingerprint(q) for k, q in prompts.items()},
        }
    )


def audit(report, checkpoint=None):
    record = report["selection"]
    first = record["first"]
    second = report["second"]
    seen = set()
    start = datetime.fromisoformat(record["started"])
    end = datetime.fromisoformat(report["finished"])
    if (
        start.tzinfo is None
        or end.tzinfo is None
        or start >= end
        or not re.fullmatch("[0-9a-f]{32}", record["revision"])
    ):
        raise ValueError("Missing build or invalid dates")
    check_rows(first, initial(), seen, False)
    if record != freeze(first, record["revision"], record["started"]) or (
        checkpoint is not None and record != checkpoint
    ):
        raise ValueError("Original follow-up plan required")
    arms, prompts = plan(first)
    check_rows(second, prompts, seen, True)
    if report != stamp(
        {"selection": record, "second": second, "finished": report["finished"]}
    ):
        raise ValueError("Changed response collection")
    return {
        "topics": len(first),
        "followups": len(second),
        "ranges": sum(
            r["range"] is not None for r in [*first.values(), *second.values()]
        ),
        "held": sum(r["status"] == "withheld" for r in first.values()),
        **{
            name: summarize(first, second, choices, name == "preview")
            for name, choices in arms.items()
        },
    }


def present(report, checkpoint=None):
    results = audit(report, checkpoint)
    selection = report["selection"]
    choices = selection["choices"]["full"]
    originals = initial()
    examples = []
    for key in TOPICS:
        row = selection["first"][key]
        follow = report["second"].get(key)
        a, b = coverage(questions(key), answer(row))
        if complete(row):
            why = "The cited answer contains both reference phrases."
        elif row["status"] == "withheld":
            why = "The guard withheld the response. No follow-up was allowed."
        elif not row["source"]:
            why = "No supporting passage was returned."
        elif row["source"] != key:
            why = "The quotation is genuine, but it comes from a different article."
        else:
            why = "The source is correct, but the quotation lacks at least one expected detail."
        selected = key in choices["feedback"]
        examples.append(
            {
                "topic": book.BOOK[key]["title"],
                "question": originals[key],
                "quote": answer(row),
                "proof": row["range"],
                "diagnosis": why,
                "cues": [round(a * 100), round(b * 100)],
                "selected": selected,
                "initial": complete(row),
                "ranked": key in choices["retrieval"],
                "followup": clarify(key, row) if selected else None,
                "replacement": answer(follow) if selected else None,
                "outcome": complete(follow) if selected else None,
            }
        )
    return {
        **results,
        "examples": examples,
        "started": selection["started"],
        "id": report["id"],
    }


async def batch(client, prompts, again, status):
    progress = {}
    rows = {}
    for k, q in prompts.items():
        data, ns = await book.ask(client, q, progress)
        trace = data["trace"]
        if data.get("fallback") or data.get("policy") != "v2":
            raise ValueError("Expected ordinary v2 local chat")
        rows[k] = {
            **book.record(k, again, data, ns),
            "question_id": fingerprint(q),
            "guard": trace.get("output_guard"),
            "pipeline": trace.get("pipeline"),
            "range": trace.get("citation_range"),
        }
        status["completed"] += 1
    return rows


def save(path, data):
    with path.open("x", encoding="utf8") as out:
        json.dump(data, out, indent=2, allow_nan=False)
        out.write("\n")


async def collect(path, northstar):
    checkpoint = path.with_suffix(".selection.json")
    if path.exists() or checkpoint.exists() or path.suffix != ".json":
        raise ValueError("Choose a fresh report path")
    link = Northstar(
        json.loads(Path(".local/northstar/link.json").read_text("utf8"))["checks"]
    )
    report = await observe(link, {}, lambda data: save(checkpoint, data), northstar)
    audit(report, json.loads(checkpoint.read_text("utf8")))
    save(path, report)
    return report


async def observe(link, status, checkpoint, northstar=None):
    """Collect one bounded local run. Persist the selection before further requests."""
    catalog()
    status.update(completed=0, total=len(TOPICS), stage="initial")
    meta = await link.describe()
    if northstar:
        check_sources(northstar, meta["engine"], meta["revision"])
    started = datetime.now(UTC).isoformat()
    async with httpx.AsyncClient(
        base_url="http://127.0.0.1:8020", trust_env=False, timeout=25
    ) as client:
        state = (await client.get("/api/status")).raise_for_status().json()
        if (
            state["policy"] != "v2"
            or meta["engine"] != "MiniLM"
            or state["login_required"] is not False
            or state["department"] is not None
        ):
            raise ValueError("Requires the Northstar public v2 MiniLM demo")
        first = await batch(client, initial(), False, status)
        check_rows(first, initial(), set(), False)
        frozen = freeze(first, meta["revision"], started)
        checkpoint(frozen)
        _, prompts = plan(first)
        status.update(stage="clarifications", total=len(first) + len(prompts))
        second = await batch(client, prompts, True, status)
    if (await link.describe())["revision"] != meta["revision"]:
        raise ValueError("Different build during collection")
    if northstar:
        check_sources(northstar, meta["engine"], meta["revision"])
    report = stamp(
        {
            "selection": frozen,
            "second": second,
            "finished": datetime.now(UTC).isoformat(),
        }
    )
    audit(report)
    return report


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    action = parser.add_mutually_exclusive_group(required=True)
    action.add_argument("--collect", type=Path)
    action.add_argument("--verify", type=Path)
    parser.add_argument("--northstar", type=Path)
    args = parser.parse_args()
    if args.collect and not args.northstar:
        parser.error("Supply --northstar to check the linked demo version")
    path = args.collect or args.verify
    data = (
        asyncio.run(collect(path, args.northstar))
        if args.collect
        else json.loads(path.read_text("utf8"))
    )
    if args.northstar:
        check_sources(args.northstar, "MiniLM", data["selection"]["revision"])
    print(
        json.dumps(
            audit(
                data, json.loads(path.with_suffix(".selection.json").read_text("utf8"))
            ),
            indent=2,
        )
    )
