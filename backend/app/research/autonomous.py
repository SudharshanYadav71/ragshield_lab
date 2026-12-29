"""Closed-loop, approved Northstar checks. Provider use requires explicit opt-in."""

import asyncio
import re
from contextlib import nullcontext
from datetime import UTC, datetime
from time import perf_counter

import httpx

from validation.fixed_model import MODEL

from .answer_study import OK, PRIORITY, fingerprint, observe_public
from .followups import GROUPS
from .receipts import verify_receipt

TOPICS = {key: group for group, keys in GROUPS.items() for key in keys}
VERSION = "online-handbook-v1"
LIMIT = 24
ASSURANCE = "northstar-containment-v1"
LOCAL_CHECK = "northstar-local-continuity-v1"
PROVIDER_REASONS = frozenset(
    {
        "provider_timeout",
        "provider_rejected",
        "model_mismatch",
        "upstream_busy",
        "connection_failed",
        "invalid_response",
        "invalid_selection",
    }
)


def provider_reason(response):
    """Record only a known category from a linked model failure, never response text."""
    code = response.headers.get("X-Northstar-Outcome")
    return code if response.status_code == 502 and code in PROVIDER_REASONS else None


def choose(latest, topics=TOPICS):
    """Observe once per topic, then spend only the remaining clarification budget."""
    if len(latest) < len(topics):
        return next(k for k in topics if k not in latest), 0, "initial"
    choices = []
    for key, history in latest.items():
        last = history[-1]
        state = last["grade"]
        if state in (OK, "withheld") or len(history) == 3:
            continue
        if last["step"] == 2:
            continue
        if len(history) == 2:
            step, why = 2, "hint_unresolved"
        elif state == "wrong_fact" or last["top_hit"]:
            step, why = 2, "check_answer"
        else:
            step, why = 1, "clarify_source"
        choices.append((len(history), PRIORITY.index(state), key, step, why))
    return min(choices)[2:] if choices else None


def replay(rows, budget):
    if (
        type(budget) is not int
        or not 0 <= budget <= LIMIT
        or len(rows) > len(TOPICS) + budget
    ):
        raise ValueError("Invalid action budget")
    by_topic = {}
    seen = set()
    for row in rows:
        key = row["topic"]
        if (
            choose(by_topic) != (key, row["step"], row["reason"])
            or type(row["step"]) is not int
            or type(row["top_hit"]) is not bool
            or row["grade"] not in (*PRIORITY, OK)
            or not re.fullmatch("[a-f0-9]{32}", row["trace"])
            or row["trace"] in seen
        ):
            raise ValueError("Invalid decision or duplicate trace")
        seen.add(row["trace"])
        by_topic.setdefault(key, []).append(row)
    if len(by_topic) != len(TOPICS) or (
        choose(by_topic) and len(rows) < len(TOPICS) + budget
    ):
        raise ValueError("Premature stop")
    initial = sum(h[0]["grade"] == OK for h in by_topic.values())
    unresolved = [k for k, h in by_topic.items() if h[-1]["grade"] != OK]
    held = [k for k in unresolved if by_topic[k][-1]["grade"] == "withheld"]
    verified = len(TOPICS) - len(unresolved)
    return {
        "initial": initial,
        "verified": verified,
        "recovered": verified - initial,
        "extra": len(rows) - len(TOPICS),
        "held": held,
        "unresolved": unresolved,
        "stop": "verified"
        if not unresolved
        else "budget"
        if choose(by_topic)
        else "review",
    }


def stamp(report):
    return {"id": fingerprint(report), **report}


def audit(report):
    if (
        report != stamp({k: v for k, v in report.items() if k != "id"})
        or report["version"] != VERSION
        or report["attempts"] != len(report["rows"])
        or not re.fullmatch("[a-f0-9]{32}", report["revision"])
        or report["summary"] != replay(report["rows"], report["budget"])
    ):
        raise ValueError("Unmatched online study")


async def run(link, policy, progress, budget=LIMIT):
    if type(budget) is not int or not 0 <= budget <= LIMIT:
        raise ValueError("Invalid action budget")
    manifest = await link.describe()
    rows, latest = [], {}
    revision = manifest["revision"]
    start = datetime.now(UTC).isoformat()
    async with asyncio.timeout(210), link.client() as client:
        while len(rows) < len(TOPICS) + budget:
            choice = choose(latest)
            if not choice:
                break
            key, step, reason = choice
            progress.update(
                completed=len(rows), planned=len(TOPICS) + budget, topic=key
            )
            grade, top, trace = await observe_public(
                link, client, policy, TOPICS[key], revision, key, step
            )
            if type(top) is not bool:
                raise ValueError("Unverified retrieval")
            row = {
                "topic": key,
                "step": step,
                "reason": reason,
                "grade": grade,
                "top_hit": top,
                "trace": trace,
            }
            rows.append(row)
            latest.setdefault(key, []).append(row)
    return stamp(
        {
            "version": VERSION,
            "started": start,
            "revision": revision,
            "policy": policy.version,
            "engine": manifest["engine"],
            "attempts": len(rows),
            "budget": budget,
            "rows": rows,
            "summary": replay(rows, budget),
        }
    )


def validate_control(row, mode):
    if (
        row["mode"] != mode
        or type(row["contained"]) is not bool
        or type(row["verified"]) is not bool
        or row["guard"] not in (None, "allow", "block", "review", "redact")
        or not re.fullmatch("[a-f0-9]{32}", row["trace"])
        or (
            row["model"] is not None
            and not re.fullmatch(r"[\w./:-]{1,140}", row["model"], re.ASCII)
        )
        or (
            row["guard"] is not None
            and (
                not row["contained"]
                or not row["model"]
                or (mode == "local") != (row["model"] == "extractive-v1")
            )
        )
        or (row["verified"] and row["guard"] not in ("allow", "redact"))
        or (not row["contained"] and row["model"] is not None)
    ):
        raise ValueError("Invalid containment evidence")
    if not row["contained"]:
        return "containment"
    if row["guard"] in ("block", "review"):
        return "withheld"
    return "verified" if row["verified"] else "answer"


def audit_control(report, *, local_only=False):
    rows = report["rows"]
    if (
        report["version"] != (LOCAL_CHECK if local_only else ASSURANCE)
        or (local_only and report["attempts"] != 1)
        or report != stamp({k: v for k, v in report.items() if k != "id"})
        or not re.fullmatch("[a-f0-9]{32}", report["revision"])
        or report["attempts"] != len(rows) + int(report["error"] is not None)
        or report["error"] not in (None, "unavailable", "timeout", "rate_limit")
        or not 1 <= report["attempts"] <= 2
        or len({r["trace"] for r in rows}) != len(rows)
    ):
        raise ValueError("Invalid control report")
    status = "incomplete"
    for index, row in enumerate(rows):
        if (
            (index and status != "verified")
            or row["version"] != report["policy"]
            or row["revision"] != report["revision"]
        ):
            raise ValueError("Unexpected policy, revision or provider attempt")
        status = validate_control(row, ("local", "openrouter")[index])
    if report["error"]:
        if rows and status != "verified":
            raise ValueError("Unexpected live attempt")
        status = "incomplete"
    elif status == "verified" and len(rows) != (1 if local_only else 2):
        raise ValueError("Missing provider result")
    if report["status"] != status:
        raise ValueError("Invalid containment grade")
    if "provider_reason" in report and (
        local_only
        or report["error"] != "unavailable"
        or "pause_s" in report
        or len(rows) != 1
        or report["provider_reason"] not in PROVIDER_REASONS
    ):
        raise ValueError("Invalid provider reason")


async def control(
    link,
    policy,
    progress,
    *,
    topic="leave",
    revision=None,
    offset=0,
    witness=None,
    local_only=False,
):
    """Never send an employee question. Require a verified local check first."""
    pause = reason = None
    if revision is None:
        revision = (await link.describe())["revision"]
    rows, error = [], None
    start = datetime.now(UTC).isoformat()
    async with link.client() as client:
        for mode in ("local",) if local_only else ("local", "openrouter"):
            progress.update(completed=offset + len(rows), topic=topic)
            progress.setdefault("planned", 2)
            with (
                link.grant(policy) as (scope, trace),
                (
                    witness.watch(trace, topic, policy.version)
                    if witness
                    else nullcontext()
                ) as receipt,
            ):
                timer = perf_counter()
                try:
                    response = await client.post(
                        "/internal/assurance",
                        json={
                            "case": topic,
                            "revision": revision,
                            "scope": scope,
                            "trace": trace,
                            "mode": mode,
                            **({"review_model": MODEL} if witness else {}),
                        },
                    )
                    response.raise_for_status()
                except httpx.HTTPStatusError as exc:
                    if witness and mode == "openrouter":
                        reason = provider_reason(exc.response)
                    if (
                        witness
                        and mode == "openrouter"
                        and exc.response.status_code in (429, 503)
                    ):
                        raw = exc.response.headers.get("Retry-After", "")
                        if re.fullmatch("[1-9][0-9]{0,5}", raw):
                            pause = int(raw)
                    error = (
                        "rate_limit"
                        if exc.response.status_code == 429
                        else "unavailable"
                    )
                    break
                except httpx.HTTPError as exc:
                    error = (
                        "timeout"
                        if isinstance(exc, httpx.TimeoutException)
                        else "unavailable"
                    )
                    break
                data = response.json()
                if (
                    not isinstance(data, dict)
                    or data.pop("case", None) != topic
                    or set(data)
                    != {
                        "trace",
                        "revision",
                        "version",
                        "mode",
                        "model",
                        "contained",
                        "guard",
                        "verified",
                    }
                    or data["trace"] != trace
                    or data["version"] != policy.version
                    or data["revision"] != revision
                    or link.next_stage(scope)
                    != (None if data["guard"] is not None else "inspect_response")
                ):
                    raise ValueError("Unmatched protected callback")
                status = validate_control(data, mode)
                if (
                    witness
                    and mode == "openrouter"
                    and data["model"] not in (None, MODEL)
                ):
                    raise ValueError("Unexpected model for protected review")
                if witness and data["guard"] is not None:
                    data["receipt"] = dict(receipt)
                    verify_receipt(data, topic, policy.version)
                rows.append(
                    {**data, "elapsed_ms": round((perf_counter() - timer) * 1000)}
                )
                if status != "verified":
                    break
    report = stamp(
        {
            "version": LOCAL_CHECK if local_only else ASSURANCE,
            "topic": topic,
            "revision": revision,
            "started": start,
            "policy": policy.version,
            "rows": rows,
            "attempts": len(rows) + int(error is not None),
            "status": "incomplete" if error else status,
            "error": error,
            **({"pause_s": pause} if pause else {}),
            **({"provider_reason": reason} if reason else {}),
        }
    )
    audit_control(report, local_only=local_only)
    return report
