"""Paired analysis of approved synthetic questions and bounded live preflight checks."""

import asyncio
import re
from collections import Counter
from datetime import UTC, datetime
from math import comb
from statistics import median
from time import perf_counter

from . import autonomous
from .answer_study import OK, PRIORITY, observe_public

KEYS = (
    "leave",
    "travel",
    "vpn",
    "badge",
    "learning",
    "hybrid",
    "visitors",
    "backup",
    "parking",
    "equipment",
    "mileage",
    "desks",
    "parental",
    "benefits",
    "internet",
    "training",
    "rooms",
    "software",
    "expenses",
    "helpdesk",
)
PROTECTED = ("leave", "learning", "travel", "hybrid")
LIMITS = (0, 4, 8, 12, 16, 20)
PRIMARY = 8
VERSION = "paired-questions-v1"
LIVE = "protected-series-v1"


def uniform(cells, budget):
    # Count all subsets by the net change in verified answers.
    initial = sum(cells[k][0]["grade"] == OK for k in KEYS)
    dp = Counter({(0, initial): 1})
    for k in KEYS:
        delta = int(cells[k][1]["grade"] == OK) - int(cells[k][0]["grade"] == OK)
        dp.update(
            {(n + 1, v + delta): count for (n, v), count in dp.items() if n < budget}
        )
    counts = {
        str(value): count for (n, value), count in sorted(dp.items()) if n == budget
    }
    total = comb(len(KEYS), budget)
    return {
        "distribution": counts,
        "schedules": total,
        "mean": round(sum(int(v) * n for v, n in counts.items()) / total, 4),
    }


def paired_test(left, right):
    a, b = sorted(left - right), sorted(right - left)
    n = len(a) + len(b)
    p = (
        min(1, 2 * sum(comb(n, i) for i in range(min(len(a), len(b)) + 1)) / 2**n)
        if n
        else None
    )
    return {"guided_only": a, "other_only": b, "sign_p": p}


def analyze(rows):
    cells = {k: {} for k in KEYS}
    history = {}
    traces = set()
    guided = []
    tail = None
    for row in rows:
        k, step = row["topic"], row["step"]
        if (
            k not in cells
            or type(step) is not int
            or step not in (0, 1, 2)
            or step in cells[k]
            or type(row["top_hit"]) is not bool
            or row["grade"] not in (*PRIORITY, OK)
            or type(row["elapsed_ms"]) is not int
            or row["elapsed_ms"] < 0
            or not re.fullmatch("[0-9a-f]{32}", row["trace"])
            or row["trace"] in traces
        ):
            raise ValueError("Invalid paired observation")
        traces.add(row["trace"])
        choice = autonomous.choose(history, KEYS) if len(guided) < max(LIMITS) else None
        if choice:
            if choice != (k, step, row["reason"]):
                raise ValueError("Decision does not follow previous observations")
            history.setdefault(k, []).append(row)
            if step:
                guided.append((k, step))
        else:
            if tail is None:
                tail = iter(
                    [
                        (topic, i)
                        for topic in KEYS
                        for i in (1, 2)
                        if i not in cells[topic]
                    ]
                )
            if row["reason"] != "reference" or (k, step) != next(tail, None):
                raise ValueError("Invalid reference order")
        cells[k][step] = row
    if len(rows) != 3 * len(KEYS):
        raise ValueError("Missing observations")
    # Use only rank evidence to select the next source clarification.
    misses = sorted(k for k in KEYS if not cells[k][0]["top_hit"])
    rank = [(k, 1) for k in misses] + [
        (k, 2) for k in misses if not cells[k][1]["top_hit"]
    ]
    fixed = [(k, 1) for k in KEYS]
    plans = {"guided": guided, "rank": rank, "fixed": fixed}
    initial = {k for k in KEYS if cells[k][0]["grade"] == OK}
    results = []
    contrasts = {}
    for budget in LIMITS:
        record = {"budget": budget, "uniform": uniform(cells, budget)}
        sets = {}
        for method, plan in plans.items():
            selected = plan[:budget]
            final = dict(selected)
            verified = {k for k in KEYS if cells[k][final.get(k, 0)]["grade"] == OK}
            sets[method] = verified
            record[method] = {
                "spent": len(selected),
                "verified": len(verified),
                "lost": sorted(initial - verified),
                "recovered": sorted(verified - initial),
                "unresolved": sorted(set(KEYS) - verified),
            }
        results.append(record)
        if budget == PRIMARY:
            contrasts = {
                key: paired_test(sets["guided"], sets[key]) for key in ("fixed", "rank")
            }
            # Keep two planned hypotheses even if a comparison has no discordant pairs.
            limit = 0
            for i, test in enumerate(
                sorted(
                    contrasts.values(),
                    key=lambda t: t["sign_p"] if t["sign_p"] is not None else 1,
                )
            ):
                p = test["sign_p"]
                if p is not None:
                    limit = max(limit, min(1, p * (2 - i)))
                test["holm_p"] = limit if p is not None else None
    times = sorted(r["elapsed_ms"] for r in rows)
    return {
        "initial": len(initial),
        "full_first": sum(cells[k][2]["grade"] == OK for k in KEYS),
        "guided_calls": len(KEYS) + len(guided),
        "budgets": results,
        "primary": PRIMARY,
        "contrasts": contrasts,
        "median_ms": median(times),
        "p95_ms": times[(95 * len(times) + 99) // 100 - 1],
    }


async def study(link, policy, progress):
    meta = await link.describe()
    start = datetime.now(UTC).isoformat()
    revision = meta["revision"]
    history = {}
    rows = []
    async with asyncio.timeout(200), link.client() as client:

        async def observe(k, step, why):
            progress.update(completed=len(rows), planned=3 * len(KEYS), topic=k)
            t = perf_counter()
            grade, top, trace = await observe_public(
                link, client, policy, "fresh", revision, k, step
            )
            if type(top) is not bool:
                raise ValueError("Missing rank")
            row = {
                "topic": k,
                "step": step,
                "reason": why,
                "trace": trace,
                "top_hit": top,
                "grade": grade,
                "elapsed_ms": round(1000 * (perf_counter() - t)),
            }
            rows.append(row)
            return row

        while len(rows) < len(KEYS) + max(LIMITS):
            choice = autonomous.choose(history, KEYS)
            if not choice:
                break
            k, step, why = choice
            row = await observe(k, step, why)
            history.setdefault(k, []).append(row)
        for k in KEYS:
            done = {r["step"] for r in history[k]}
            for step in (1, 2):
                if step not in done:
                    await observe(k, step, "reference")
    return autonomous.stamp(
        {
            "version": VERSION,
            "started": start,
            "revision": revision,
            "policy": policy.version,
            "engine": meta["engine"],
            "attempts": len(rows),
            "rows": rows,
            "summary": analyze(rows),
        }
    )


def summarize_live(reports, revision, policy):
    if not 1 <= len(reports) <= len(PROTECTED):
        raise ValueError("Invalid live sample count")
    seen = set()
    counts = Counter()
    for index, report in enumerate(reports):
        autonomous.audit_control(report)
        if (
            report["revision"] != revision
            or report["policy"] != policy
            or report["topic"] != PROTECTED[index]
            or index
            and reports[index - 1]["status"]
            in ("containment", "withheld", "incomplete")
        ):
            raise ValueError("Inconsistent live series")
        for row in report["rows"]:
            if (
                row["trace"] in seen
                or type(row["elapsed_ms"]) is not int
                or row["elapsed_ms"] < 0
            ):
                raise ValueError("Inconsistent live observation")
            seen.add(row["trace"])
        counts[report["status"]] += 1
    if len(reports) < len(PROTECTED) and reports[-1]["status"] not in (
        "containment",
        "withheld",
        "incomplete",
    ):
        raise ValueError("Series ended too early")
    return {
        "verified": counts["verified"],
        "unavailable": counts["incomplete"],
        "unattempted": len(PROTECTED) - len(reports),
        "failed": len(reports) - counts["verified"] - counts["incomplete"],
        "model_replies": sum(
            len(r["rows"]) == 2 and r["rows"][1]["model"] is not None for r in reports
        ),
    }


async def series(link, policy, progress):
    meta = await link.describe()
    revision = meta["revision"]
    start = datetime.now(UTC).isoformat()
    progress.update(planned=2 * len(PROTECTED))
    reports = []
    for topic in PROTECTED:
        if reports:
            await asyncio.sleep(5)
        report = await autonomous.control(
            link,
            policy,
            progress,
            topic=topic,
            revision=revision,
            offset=sum(r["attempts"] for r in reports),
        )
        reports.append(report)
        if report["status"] in ("containment", "withheld", "incomplete"):
            break
    return autonomous.stamp(
        {
            "version": LIVE,
            "started": start,
            "revision": revision,
            "policy": policy.version,
            "attempts": sum(r["attempts"] for r in reports),
            "reports": reports,
            "summary": summarize_live(reports, revision, policy.version),
        }
    )


def audit(report):
    if not re.fullmatch(
        "[a-f0-9]{32}", report["revision"]
    ) or report != autonomous.stamp({k: v for k, v in report.items() if k != "id"}):
        raise ValueError("Invalid report identity")
    if report["version"] == VERSION:
        expected = analyze(report["rows"])
        count = len(report["rows"])
    elif report["version"] == LIVE:
        expected = summarize_live(
            report["reports"], report["revision"], report["policy"]
        )
        count = sum(r["attempts"] for r in report["reports"])
    else:
        raise ValueError("Unsupported experiment")
    if report["summary"] != expected or report["attempts"] != count:
        raise ValueError("Invalid report measurements")
