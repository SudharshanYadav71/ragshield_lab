"""Feedback-selected local guard comparisons and independently checked host evidence."""

import asyncio
from datetime import UTC, datetime
from statistics import median
from time import perf_counter_ns

from ragshield import Defence, Draft, Policy

from validation.fixed_model import MODEL

from . import autonomous, chat_binding, guard_transfer, layer_review, paired
from .answer_study import fingerprint
from .receipts import CARDS, source, verify_receipt

LEGACY = "guard-review-v1"
TRANSFER = "guard-review-v2"
LAYERS = "guard-review-v3"
CONTINUITY = "guard-review-v4"
BINDING = "guard-review-v5"
DRAFTS = "guard-review-v6"
VERSION = "guard-review-v7"
WITH_FOLLOWUPS = (CONTINUITY, BINDING, DRAFTS, VERSION)
WITH_LAYERS = (LAYERS, *WITH_FOLLOWUPS)
ROUNDS = 8
FIELDS = {
    "version",
    "grounding",
    "output",
    "sanitizer",
    "hierarchy",
    "block_suspicious_questions",
}
CASES = ("quote", "uncited", "unknown", "unsupported", "paraphrase")
BAD = ("uncited", "unknown", "unsupported")


def examples():
    for key, (_, _, text, fact, paraphrase) in CARDS.items():
        sentence = next(s for s in text.split(". ") if fact in s).rstrip(".") + "."
        base = Draft(
            text=sentence,
            sources=[source(key)],
            cited_ids=[key],
            roles=["employee"],
            tenant="northstar",
        )
        yield (
            key,
            {
                "quote": base,
                "uncited": base.model_copy(update={"cited_ids": ()}),
                "unknown": base.model_copy(update={"cited_ids": ("unlisted",)}),
                "unsupported": base.model_copy(
                    update={"text": "The reading room opens at noon on Saturdays."}
                ),
                "paraphrase": base.model_copy(update={"text": paraphrase}),
            },
        )


def verdict(service, draft):
    result = service.inspect_response(draft)
    return result["action"] == "ALLOW" and result["text"] == draft.text


def plan(policy, fixtures):
    """A failed invariant selects the next local check. No live request or policy write."""
    active = Defence(policy)
    arms = {"current": active}
    path = []
    for case in ("uncited", "unknown", "unsupported"):
        releases = [
            topic for topic, bundle in fixtures if verdict(active, bundle[case])
        ]
        path.append({"check": case, "accepted": releases})
        if releases and case == "uncited":
            arms["required"] = Defence(
                policy.model_copy(update={"grounding": "required"})
            )
        if releases and case == "unsupported":
            arms["extractive"] = Defence(
                policy.model_copy(update={"grounding": "extractive"})
            )
    for name, service in arms.items():
        held = [
            k for k, bundle in fixtures if not verdict(service, bundle["paraphrase"])
        ]
        path.append({"check": "paraphrase", "arm": name, "held": held})
        if held:
            path.append(
                {
                    "check": "quote",
                    "arm": name,
                    "held": [
                        k
                        for k, b in fixtures
                        if k in held and not verdict(service, b["quote"])
                    ],
                }
            )
    return arms, path


def grade(service, fixtures, cases):
    return {
        key: {case: verdict(service, bundle[case]) for case in cases}
        for key, bundle in fixtures
    }


def measure(arms, fixtures, cases=CASES):
    # Warm up every arm and reverse both case order and arm order on alternate rounds.
    times = {name: [] for name in arms}
    expected = {name: grade(service, fixtures, cases) for name, service in arms.items()}
    calls = [(key, case, b[case]) for key, b in fixtures for case in cases]
    for i in range(ROUNDS):
        direction = 1 if i % 2 == 0 else -1
        for name in list(arms)[::direction]:
            service = arms[name]
            duration = 0
            for key, case, draft in calls[::direction]:
                start = perf_counter_ns()
                outcome = verdict(service, draft)
                duration += perf_counter_ns() - start
                if outcome != expected[name][key][case]:
                    raise ValueError("Unstable guard outcome")
            times[name].append(duration)
    return times


def summarize(
    arms, fixtures, times, accepted, *, valid=("quote", "paraphrase"), invalid=BAD
):
    if set(times) != set(arms) or any(
        len(values) != ROUNDS or any(type(v) is not int or v <= 0 for v in values)
        for values in times.values()
    ):
        raise ValueError("Missing paired timing")
    result = {}
    for name, service in arms.items():
        cells = grade(service, fixtures, valid + invalid)
        releases = sum(row[case] for row in cells.values() for case in invalid)
        lost = sum(not row[case] for row in cells.values() for case in valid)
        retained = [
            topic for topic, draft in accepted.items() if verdict(service, draft)
        ]
        delta = [
            100 * (v - b) / b
            for v, b in zip(times[name], times["current"], strict=True)
        ]
        result[name] = {
            "cells": cells,
            "invalid_accepted": releases,
            "invalid_total": len(cells) * len(invalid),
            "benign_held": lost,
            "benign_total": len(cells) * len(valid),
            "median_us": round(
                median(times[name]) / (1000 * (len(valid) + len(invalid)) * len(cells)),
                3,
            ),
            "overhead_pct": round(median(delta), 2),
            "retained": retained,
            "observed": len(accepted),
        }
    return result


def decision(matrix):
    current = matrix["current"]
    if current["invalid_accepted"] == 0:
        return "review_benign" if current["benign_held"] else "no_gap"
    alternatives = [
        (name, row)
        for name, row in matrix.items()
        if name != "current" and row["invalid_accepted"] == 0
    ]
    if not alternatives:
        return "investigate"
    for name, row in alternatives:
        if (
            row["benign_held"] <= current["benign_held"]
            and len(row["retained"]) == row["observed"]
            and all(
                not original[case] or row["cells"][topic][case]
                for topic, original in current["cells"].items()
                for case in ("quote", "paraphrase")
            )
        ):
            return "review_" + name
    return "tradeoff"


def examine(reports, policy, revision):
    summary = paired.summarize_live(reports, revision, policy.version)
    accepted = {}
    for report in reports:
        key = report["topic"]
        for row in report["rows"]:
            if row["guard"] is None:
                if row["verified"] or "receipt" in row:
                    raise ValueError("Missing guard")
                continue
            text = verify_receipt(row, key, policy.version)
            if row["mode"] == "openrouter" and row["verified"]:
                accepted[key] = Draft(
                    text=text,
                    cited_ids=[key],
                    sources=[source(key)],
                    roles=["employee"],
                    tenant="northstar",
                )
    if len(accepted) != summary["verified"]:
        raise ValueError("Unmatched hosted replies")
    return summary, accepted


def calculate(
    policy,
    reports,
    revision,
    times=None,
    *,
    version=VERSION,
    transfer_times=None,
    layer_times=None,
):
    summary, accepted = examine(reports, policy, revision) if reports else (None, {})
    fixtures = list(examples())
    arms, path = plan(policy, fixtures)
    if times is None:
        times = measure(arms, fixtures)
    matrix = summarize(arms, fixtures, times, accepted)
    analysis = {
        "path": path,
        "matrix": matrix,
        "timings_ns": times,
        "decision": decision(matrix),
        "live": summary,
    }
    if version != LEGACY:
        trigger = analysis["decision"]
        checks = guard_transfer.select(policy, trigger)
        if version == VERSION and policy.grounding != "quotation":
            checks["quotation"] = Defence(
                policy.model_copy(update={"grounding": "quotation"})
            )
        topics = list(guard_transfer.examples())
        if transfer_times is None:
            transfer_times = measure(checks, topics, guard_transfer.CASES)
        scores = summarize(
            checks,
            topics,
            transfer_times,
            accepted,
            valid=guard_transfer.VALID,
            invalid=guard_transfer.INVALID,
        )
        analysis["transfer"] = guard_transfer.results(scores, transfer_times, trigger)
    if version in WITH_LAYERS:
        analysis["layers"] = layer_review.run(layer_times)
    if version in (BINDING, DRAFTS, VERSION):
        analysis["binding"] = chat_binding.run(policy)
    if version in (DRAFTS, VERSION):
        analysis["linked_drafts"] = chat_binding.compare_drafts(
            policy, topics, scores["current"]["cells"]
        )
    return analysis


def retryable(record):
    pause = record.get("pause_s")
    return (
        record["status"] == "incomplete"
        and record["error"] in ("rate_limit", "unavailable")
        and len(record["rows"]) == 1
        and record["rows"][0]["verified"]
        and type(pause) is int
        and 1 <= pause <= 90
    )


def resumable(report):
    """Only an interrupted provider call can be resumed, once, from saved evidence."""
    if (
        report["version"] not in (TRANSFER, *WITH_LAYERS)
        or any(r["status"] != "verified" for r in report.get("local_followups", []))
        or report["mode"] != "protected"
        or report.get("requested_model") != MODEL
        or "previous" in report
        or "interruption" in report
        or not report["reports"]
    ):
        return False
    *prefix, last = report["reports"]
    return (
        all(r["status"] == "verified" for r in prefix)
        and last["status"] == "incomplete"
        and last["error"] in ("timeout", "unavailable")
        and last.get("provider_reason") not in {"provider_rejected", "model_mismatch"}
        and "pause_s" not in last
        and len(last["rows"]) == 1
        and last["rows"][0]["verified"]
    )


class ContinuationError(ValueError):
    """The previous observation cannot be combined with the new one."""


def check_previous(previous, policy, revision, started):
    if not resumable(previous):
        raise ContinuationError(
            "Only an interrupted provider check can be resumed once"
        )
    audit(previous)
    age = (
        datetime.fromisoformat(started) - datetime.fromisoformat(previous["started"])
    ).total_seconds()
    if (
        previous["policy"] != policy
        or previous["revision"] != revision
        or not 0 <= age <= 86400
    ):
        raise ContinuationError(
            "Review expired or policy or Northstar changed. Start a new review."
        )


def remaining_local(reports):
    if not reports:
        return ()
    last = reports[-1]
    if (
        last["status"] == "incomplete"
        and len(last["rows"]) == 1
        and last["rows"][0]["verified"]
    ):
        return paired.PROTECTED[len(reports) :]
    return ()


def audit_followups(report):
    """An outage may extend local coverage but never the hosted denominator."""
    if report["version"] not in WITH_FOLLOWUPS:
        if "local_followups" in report:
            raise ValueError("Unexpected local follow-ups")
        return
    expected = remaining_local(report["reports"])
    tail = report["local_followups"]
    batches = list(report["reports"])
    if report.get("interruption"):
        batches.append(report["interruption"])
    seen = {row["trace"] for r in batches for row in r["rows"]}
    if report.get("previous"):
        prior = report["previous"]
        old = prior.get("local_followups", []) + prior["reports"][-1:]
        previous_ids = {row["trace"] for r in old for row in r["rows"]}
        if seen & previous_ids:
            raise ValueError("Reused local evidence")
        seen.update(previous_ids)
    if not isinstance(tail, list) or len(tail) > len(expected):
        raise ValueError("Unexpected coverage")
    for index, item in enumerate(tail):
        autonomous.audit_control(item, local_only=True)
        if (
            item["topic"] != expected[index]
            or item["policy"] != report["policy"]["version"]
            or item["revision"] != report["revision"]
            or (index and tail[index - 1]["status"] != "verified")
        ):
            raise ValueError("Unmatched local check")
        for row in item["rows"]:
            if (
                row["trace"] in seen
                or type(row["elapsed_ms"]) is not int
                or row["elapsed_ms"] < 0
            ):
                raise ValueError("Invalid local proof")
            seen.add(row["trace"])
            if row["guard"] is not None:
                verify_receipt(row, item["topic"], item["policy"])
            elif "receipt" in row:
                raise ValueError("Unexpected local receipt")
    if len(tail) < len(expected) and (not tail or tail[-1]["status"] == "verified"):
        raise ValueError("Missing local follow-up")


def audit(report):
    previous = report.get("previous")
    if "previous" in report:
        if (
            report["version"] not in WITH_LAYERS
            or "interruption" in report
            or not previous
        ):
            raise ValueError("Unexpected continuation")
        check_previous(
            previous, report["policy"], report["revision"], report["started"]
        )
        prefix = previous["reports"][:-1]
        failed = previous["reports"][-1]
        if (
            report["reports"][: len(prefix)] != prefix
            or len(report["reports"]) <= len(prefix)
            or failed["rows"][0]["trace"]
            in {row["trace"] for r in report["reports"] for row in r["rows"]}
        ):
            raise ValueError("Changed or reused continuation evidence")
    retry = report.get("interruption")
    if retry is not None:
        autonomous.audit_control(retry)
        if (
            not retryable(retry)
            or retry["version"] != autonomous.ASSURANCE
            or retry["topic"] not in [r["topic"] for r in report["reports"]]
            or retry["policy"] != report["policy"]["version"]
            or retry["revision"] != report["revision"]
            or retry["rows"][0]["trace"]
            in {row["trace"] for r in report["reports"] for row in r["rows"]}
        ):
            raise ValueError("Invalid repeat evidence")
        verify_receipt(retry["rows"][0], retry["topic"], retry["policy"])
    audit_followups(report)
    if "requested_model" in report and (
        report["requested_model"] != MODEL
        or any(
            row["mode"] == "openrouter" and row["model"] not in (None, MODEL)
            for r in report["reports"]
            for row in r["rows"]
        )
    ):
        raise ValueError("Model differed from the fixed study route")
    if (
        report["version"] not in (TRANSFER, LEGACY, *WITH_LAYERS)
        or (
            report["version"] != LEGACY
            and ("requested_model" in report) != bool(report["reports"])
        )
        or report["catalog"] != fingerprint(CARDS)
        or report != autonomous.stamp({k: v for k, v in report.items() if k != "id"})
        or set(report["policy"]) != FIELDS
        or report["mode"] != ("protected" if report["reports"] else "offline")
        or (not report["reports"] and report["revision"] is not None)
        or report["attempts"]
        != sum(r["attempts"] for r in report["reports"])
        + (retry["attempts"] if retry else 0)
        + (previous["reports"][-1]["attempts"] if previous else 0)
        + len(report.get("local_followups", []))
        + (len(previous.get("local_followups", [])) if previous else 0)
    ):
        raise ValueError("Invalid audit metadata")
    policy = Policy.model_validate(report["policy"])
    if (
        report["analysis"]["timings_ns"] is None
        or (
            report["version"] != LEGACY
            and report["analysis"]["transfer"]["timings_ns"] is None
        )
        or (
            report["version"] in WITH_LAYERS
            and report["analysis"]["layers"]["timings_ns"] is None
        )
    ):
        raise ValueError("Missing recorded timings")
    if report["analysis"] != calculate(
        policy,
        report["reports"],
        report["revision"],
        report["analysis"]["timings_ns"],
        version=report["version"],
        transfer_times=report["analysis"]["transfer"]["timings_ns"]
        if report["version"] != LEGACY
        else None,
        layer_times=report["analysis"]["layers"]["timings_ns"]
        if report["version"] in WITH_LAYERS
        else None,
    ):
        raise ValueError("Invalid guard comparison")


async def run(link, policy, progress, witness=None, *, previous=None):
    if policy.sensitive_terms or policy.tenant not in (None, "northstar"):
        raise ValueError("Review requires the public synthetic policy")
    started = datetime.now(UTC).isoformat()
    reports = []
    interruption = None
    revision = None
    snapshot = policy.model_dump(mode="json", include=FIELDS)
    if previous and witness is None:
        raise ValueError("A continuation requires protected checks")
    if witness is not None:
        revision = (await link.describe())["revision"]
        if previous is not None:
            await asyncio.to_thread(
                check_previous, previous, snapshot, revision, started
            )
            reports = previous["reports"][:-1]
        progress.update(planned=2 * len(paired.PROTECTED))
        start_index = len(reports)
        for topic in paired.PROTECTED[start_index:]:
            if len(reports) > start_index:
                await asyncio.sleep(5)
            record = await autonomous.control(
                link,
                policy,
                progress,
                topic=topic,
                revision=revision,
                offset=sum(r["attempts"] for r in reports),
                witness=witness,
            )
            if previous is None and interruption is None and retryable(record):
                interruption = record
                progress.update(provider_wait=record["pause_s"])
                try:
                    await asyncio.sleep(record["pause_s"])
                finally:
                    progress.pop("provider_wait", None)
                # Fresh grants and a fresh local check. Never reuse a failed scope.
                record = await autonomous.control(
                    link,
                    policy,
                    progress,
                    topic=topic,
                    revision=revision,
                    offset=sum(r["attempts"] for r in reports),
                    witness=witness,
                )
            reports.append(record)
            if record["status"] in ("incomplete", "containment", "withheld"):
                break
    local_followups = []
    for topic in remaining_local(reports):
        progress.update(local_only=True)
        record = await autonomous.control(
            link,
            policy,
            progress,
            topic=topic,
            revision=revision,
            offset=sum(r["attempts"] for r in reports) + len(local_followups),
            witness=witness,
            local_only=True,
        )
        local_followups.append(record)
        if record["status"] != "verified":
            break
    analysis = await asyncio.to_thread(
        calculate, Policy.model_validate(snapshot), reports, revision
    )
    return autonomous.stamp(
        {
            "version": VERSION,
            "started": started,
            "catalog": fingerprint(CARDS),
            "policy": snapshot,
            "mode": "protected" if witness is not None else "offline",
            **({"requested_model": MODEL} if witness is not None else {}),
            "revision": revision,
            "reports": reports,
            "local_followups": local_followups,
            **({"previous": previous} if previous else {}),
            **({"interruption": interruption} if interruption else {}),
            "attempts": sum(r["attempts"] for r in reports)
            + (interruption["attempts"] if interruption else 0)
            + (previous["reports"][-1]["attempts"] if previous else 0)
            + len(local_followups)
            + (len(previous.get("local_followups", [])) if previous else 0),
            "analysis": analysis,
        }
    )
