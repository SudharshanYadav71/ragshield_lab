"""Paired public handbook study. No text from employee conversations or model calls."""

import argparse
import asyncio
import json
import re
import time
from datetime import UTC, datetime
from hashlib import sha256
from math import ceil
from pathlib import Path
from statistics import median

import httpx

from backend.app.northstar import Northstar
from backend.app.research.paired import audit as audit_hosted
from backend.app.research.paired import paired_test
from validation import field_study

PANEL = json.loads(Path(__file__).with_name("relevance_panel.json").read_text("utf8"))
CONFIRMATION = json.loads(
    Path(__file__).with_name("relevance_confirmation.json").read_text("utf8")
)


def digest(data):
    return sha256(json.dumps(data, sort_keys=True).encode()).hexdigest()


def public_book(folder, panel=PANEL):
    rows = json.loads((folder / "handbook.json").read_text("utf8"))
    book = {row[0]: row[4] for row in rows if len(row) == 5}
    for key, (fact, *_) in panel.items():
        if fact and fact.casefold() not in book[key].casefold():
            raise ValueError(f"Check reference for {key}")
    return book


def grade(key, row, book, panel=PANEL):
    fact = panel[key][0]
    if (
        row["topic"] != (key if fact else None)
        or type(row["ns"]) is not int
        or row["ns"] <= 0
    ):
        raise ValueError("Unexpected expected article or time")
    ids = row["retrieved"]
    if (
        not isinstance(ids, list)
        or any(not isinstance(k, str) or k not in book for k in ids)
        or len(set(ids)) != len(ids)
    ):
        raise ValueError("Unexpected reference list")
    if row["status"] == "no_evidence":
        if (
            row["source"]
            or row["range"]
            or row["guard"]
            or row["quote"] != digest(None)
        ):
            raise ValueError("Inconsistent abstention")
        return "missing" if fact else "abstained"
    source = row["source"]
    if (
        row["status"] != "answered"
        or row["guard"] != "allow"
        or source not in book
        or source not in row["retrieved"]
    ):
        raise ValueError("Missing approved local quotation")
    start, end = row["range"]
    lines = re.split(r"(?<=[.!?])\s+", book[source].strip())
    if (
        type(start) is not int
        or type(end) is not int
        or not 1 <= start <= end <= len(lines)
    ):
        raise ValueError("Invalid citation")
    quote = " ".join(lines[start - 1 : end])
    if digest(quote) != row["quote"]:
        raise ValueError("Quotation disagrees with handbook")
    if not fact:
        return "unsupported_answer"
    if source != key:
        return "wrong_source"
    return "verified" if fact.casefold() in quote.casefold() else "wrong_fact"


def summarize(report, book, panel=PANEL):
    if report["panel"] != digest(panel) or report["handbook"] != digest(book):
        raise ValueError("Study inputs changed")
    traces = set()
    for phase in ("first", "second"):
        if set(report[phase]) != set(panel):
            raise ValueError("Incomplete panel")
        for key, row in report[phase].items():
            if (
                not re.fullmatch("[0-9a-f]{32}", row["trace"])
                or row["trace"] in traces
                or grade(key, row, book, panel) != row["grade"]
                or type(row["feedback"]) is not bool
            ):
                raise ValueError("Invalid or repeated observation")
            traces.add(row["trace"])
    first, second = report["first"], report["second"]
    if field_study.assign(first)[1] != report["plans"]:
        raise ValueError("Changed follow-up selection")
    summary = field_study.compare(first, second)
    summary["alternate_correct"] = sum(
        r["grade"] in field_study.OK for r in second.values()
    )
    return summary


async def collect(path, book, panel=PANEL):
    marker = path.with_suffix(".first.json")
    if path.exists() or marker.exists():
        raise ValueError("Choose a new file")
    settings = json.loads(Path(".local/northstar/link.json").read_text("utf8"))
    link = Northstar(settings["checks"])
    meta = await link.describe()
    if meta["engine"] != "MiniLM":
        raise ValueError("Requires the linked MiniLM demo")
    report = {
        "panel": digest(panel),
        "handbook": digest(book),
        "revision": meta["revision"],
        "started": datetime.now(UTC).isoformat(),
    }
    async with httpx.AsyncClient(
        base_url="http://127.0.0.1:8020", trust_env=False, timeout=20
    ) as client:
        status = (await client.get("/api/status")).raise_for_status().json()
        if status["policy"] != "v2" or status["login_required"] or status["department"]:
            raise ValueError("Requires public demo under policy v2")
        for i, phase in enumerate(("first", "second"), 1):
            rows = report[phase] = {}
            for key in field_study.ordered(panel):
                start = time.perf_counter_ns()
                data = (
                    (
                        await client.post(
                            "/api/chat",
                            json={"question": panel[key][i], "mode": "local"},
                        )
                    )
                    .raise_for_status()
                    .json()
                )
                elapsed = time.perf_counter_ns() - start
                trace = data["trace"]
                source = (data["source"] or {}).get("id")
                span = trace.get("citation_range")
                if (
                    data["mode"] != "local"
                    or data["policy"] != "v2"
                    or data.get("fallback")
                    or data.get("provider_attempts")
                    or trace["question"] != "allow"
                    or (
                        data["status"] == "answered"
                        and (
                            data["model"] != "extractive-v1"
                            or span["article"] != source
                        )
                    )
                    or (data["status"] == "no_evidence" and data["answer"])
                ):
                    raise ValueError("Unverified local decision")
                row = {
                    "topic": key if panel[key][0] else None,
                    "ns": elapsed,
                    "source": source,
                    "retrieved": trace["retrieved_ids"],
                    "status": data["status"],
                    "trace": trace["id"],
                    "guard": trace.get("output_guard"),
                    "quote": digest(data["answer"]),
                    "range": [span["first"], span["last"]] if span else None,
                    "feedback": trace.get("feedback_recorded", False),
                }
                row["grade"] = grade(key, row, book, panel)
                rows[key] = row
            if (await link.describe())["revision"] != meta["revision"]:
                raise ValueError("Revision changed")
            if phase == "first":
                report["plans"] = field_study.assign(rows)[1]
                with marker.open("x", encoding="utf8") as f:
                    json.dump(report, f, indent=2)
                await asyncio.sleep(61)
    report["summary"] = summarize(report, book, panel)
    with path.open("x", encoding="utf8") as f:
        json.dump(report, f, indent=2)
    return report["summary"]


def verify(path, book, panel=PANEL):
    report = json.loads(path.read_text("utf8"))
    original = json.loads(path.with_suffix(".first.json").read_text("utf8"))
    if original != {k: v for k, v in report.items() if k not in {"second", "summary"}}:
        raise ValueError("First-stage checkpoint mismatch")
    result = summarize(report, book, panel)
    if report["summary"] != result:
        raise ValueError("Changed results")
    return result


def evidence(path, book, panel=PANEL):
    """Regrade both wordings but count each topic only once for paired inference."""
    result = verify(path, book, panel)
    report = json.loads(path.read_text("utf8"))
    rounds = {}
    for phase in ("first", "second"):
        rows = report[phase]
        times = sorted(row["ns"] / 1e6 for row in rows.values())
        missing = [row for row in rows.values() if row["topic"] is None]
        rounds[phase] = {
            "correct": sum(row["grade"] in field_study.OK for row in rows.values()),
            "verified_facts": sum(row["grade"] == "verified" for row in rows.values()),
            "unsupported_answers": sum(
                row["grade"] == "unsupported_answer" for row in missing
            ),
            "feedback_on_unsupported_topics": sum(row["feedback"] for row in missing),
            "feedback_on_documented_topics": sum(
                row["feedback"] for row in rows.values() if row["topic"]
            ),
            "median_ms": round(median(times), 2),
            "p95_ms": round(times[ceil(0.95 * len(times)) - 1], 2),
        }
    return {
        "revision": report["revision"],
        "started": report["started"],
        "panel": report["panel"],
        "documented": sum(bool(x[0]) for x in panel.values()),
        "undocumented": sum(not x[0] for x in panel.values()),
        "rounds": rounds,
        "feedback_vs_retrieval": {
            "feedback": result["methods"]["feedback"]["correct"],
            "retrieval": result["methods"]["rank"]["correct"],
            "budget": result["methods"]["rank"]["calls"],
            "overlap": result["overlap"],
            **result["paired"],
        },
    }


def compare_releases(before, after, book, panel=PANEL):
    """Paired repair comparison. Never pool it with the strategy comparison."""
    for path in (before, after):
        verify(path, book, panel)
    old, new = (json.loads(path.read_text("utf8")) for path in (before, after))
    if old["revision"] == new["revision"] or datetime.fromisoformat(
        old["started"]
    ) >= datetime.fromisoformat(new["started"]):
        raise ValueError("Expected successive distinct builds")

    def traces(data):
        return {
            r["trace"] for phase in ("first", "second") for r in data[phase].values()
        }

    if traces(old) & traces(new):
        raise ValueError("Shared observations across builds")

    def correct(data):
        return {k for k, row in data["first"].items() if row["grade"] in field_study.OK}

    delta = paired_test(correct(new), correct(old))
    return {
        "improved": delta["guided_only"],
        "regressed": delta["other_only"],
        "descriptive_sign_p": delta["sign_p"],
    }


def audit_all(folder, book):
    """Verify separate outcomes without counting replay as independent evidence."""
    baseline, repaired, fresh, recheck, final = (
        folder / f"relevance-{name}.json"
        for name in ("baseline", "repaired", "fresh", "recheck", "final")
    )
    seen = set()
    for path in (baseline, repaired, fresh, recheck, final):
        data = json.loads(path.read_text("utf8"))
        for phase in ("first", "second"):
            for row in data[phase].values():
                if row["trace"] in seen:
                    raise ValueError("Repeated observation across panels")
                seen.add(row["trace"])
    results = {
        "baseline": evidence(baseline, book),
        "repaired": evidence(repaired, book),
        "fresh": evidence(fresh, book, CONFIRMATION),
        "recheck": evidence(recheck, book, CONFIRMATION),
        "final": evidence(final, book),
        "repair": compare_releases(baseline, repaired, book),
        "confirmation_repair": compare_releases(fresh, recheck, book, CONFIRMATION),
    }
    hosted = json.loads(
        (folder / "relevance-protected-20261231.json").read_text("utf8")
    )
    audit_hosted(hosted)
    if (
        results["repaired"]["revision"] != results["fresh"]["revision"]
        or results["recheck"]["revision"] != results["final"]["revision"]
        or hosted["revision"] != results["repaired"]["revision"]
    ):
        raise ValueError("Build mismatch between panels")
    results["hosted"] = {
        "id": hosted["id"],
        "revision": hosted["revision"],
        **hosted["summary"],
    }
    return results


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument("--collect", type=Path)
    group.add_argument("--verify", type=Path)
    group.add_argument(
        "--audit",
        type=Path,
        help="Directory containing the paired studies and rechecks",
    )
    parser.add_argument("--northstar", type=Path, default=Path("../Northstar-Chat"))
    parser.add_argument("--confirmation", action="store_true")
    args = parser.parse_args()
    panel = CONFIRMATION if args.confirmation else PANEL
    book = public_book(args.northstar, panel)
    if args.audit:
        if args.confirmation:
            parser.error("--audit checks both panels")
        results = audit_all(args.audit, book)
    elif args.collect:
        results = asyncio.run(collect(args.collect, book, panel))
    else:
        results = verify(args.verify, book, panel)
    print(json.dumps(results, indent=2))
