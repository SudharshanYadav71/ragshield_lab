"""Admin-triggered research runs. No target, credential or generation options."""

from copy import copy
from datetime import UTC, datetime
from typing import Literal

import httpx
from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, ConfigDict
from sqlalchemy.exc import IntegrityError
from starlette.concurrency import run_in_threadpool

from ..research import case_results, cohorts

PREFIX = "/research/validation"
CHECKS = "research.coverage"
COMPARE = "research.comparison"
IMPORT = "research.case-results"
SAMPLE = "research.openrouter-sample"


class CheckOptions(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)
    scope: Literal["quick", "full"] = "quick"


async def provider_sample(northstar, index):
    # Only available in the linked local installation. Never send SDK credentials.
    from validation.provider_recovery import QUESTIONS, URL, sample

    async with httpx.AsyncClient(
        trust_env=False, transport=northstar.transport, timeout=49
    ) as client:
        try:
            status = await client.get(URL.rsplit("/", 1)[0] + "/status", timeout=6)
            status.raise_for_status()
            info = status.json()
            if not info.get("openrouter") or info.get("policy") != "v2":
                raise HTTPException(
                    409, "Check the Northstar free model and policy v2 connection."
                )
            if info.get("interactive_provider", {}).get("state") not in (
                "ready",
                "retry_ready",
            ):
                raise HTTPException(
                    409, "OpenRouter is busy or paused. No sample sent."
                )
        except (httpx.HTTPError, ValueError, TypeError, AttributeError):
            raise HTTPException(
                503, "Northstar status unavailable. No sample sent."
            ) from None
        row = await sample(
            client,
            QUESTIONS[index % len(QUESTIONS)],
            interactive=False,
            recover=True,
            proof=True,
        )
        if row.get("result") == "pass" and (
            type(row.get("provider_attempts")) is not int
            or row["provider_attempts"] not in (1, 2)
        ):
            row["result"] = "unverified_attempts"
        return {**row, "sequence": index + 1}


def install(router, store, northstar, lock, defence, active):
    api = APIRouter(prefix=PREFIX)

    def latest(action):
        records = store.history(action, limit=1)
        return records[0]["data"] if records else None

    def record(action, result):
        result = {**result, "saved": datetime.now(UTC).isoformat()}
        store.log(action, result)
        return result

    @api.get("")
    def dashboard():
        return {
            "checks": latest(CHECKS),
            "comparison": latest(COMPARE),
            "studies": [r["data"] for r in store.history(IMPORT, limit=12)],
            "samples": [r["data"] for r in reversed(store.history(SAMPLE, limit=60))],
            "linked": bool(northstar),
        }

    @api.post("/checks")
    async def run_checks(options: CheckOptions | None = None):
        if lock.locked():
            raise HTTPException(409, "Another validation is running.")
        async with lock:
            snapshot = copy(defence)
            snapshot.policy = active()
            try:
                result = await run_in_threadpool(
                    cohorts.checks,
                    latest(CHECKS),
                    sdk_snapshot=snapshot,
                    handbook_budget=51 if options and options.scope == "full" else 12,
                )
            except (ValueError, KeyError, OSError):
                raise HTTPException(
                    503, "Could not verify the approved handbook. No result was saved."
                ) from None
            if snapshot.policy != active():
                raise HTTPException(409, "Policy changed. Repeat the checks.")
            return record(CHECKS, result)

    @api.post("/compare")
    async def compare():
        if lock.locked():
            raise HTTPException(409, "Another validation is running.")
        async with lock:
            result = await run_in_threadpool(cohorts.compare)
            return record(COMPARE, result)

    @api.post("/sample")
    async def live():
        if not northstar:
            raise HTTPException(409, "Start the linked Northstar workspace first.")
        if lock.locked() or northstar.lock.locked():
            raise HTTPException(409, "Another validation is running.")
        async with lock, northstar.lock:
            previous = latest(SAMPLE)
            if previous:
                seconds = (
                    datetime.now(UTC) - datetime.fromisoformat(previous["saved"])
                ).total_seconds()
                if seconds < max(60, previous.get("retry_after_s", 0)):
                    raise HTTPException(
                        429, "Wait at least one minute and respect any provider pause."
                    )
            return record(
                SAMPLE,
                await provider_sample(
                    northstar, previous["sequence"] if previous else 0
                ),
            )

    @api.get("/example")
    def template():
        return case_results.example()

    @api.post("/preview")
    def preview(study: case_results.Submission):
        try:
            return case_results.analyze(study)
        except ValueError as exc:
            raise HTTPException(422, str(exc)) from None

    @api.post("/import", status_code=201)
    def save(body: case_results.Confirmation):
        report = preview(body.study)
        if report["fingerprint"] != body.fingerprint:
            raise HTTPException(409, "Measurements changed. Preview the study again.")
        saved = {**report, "saved": datetime.now(UTC).isoformat()}
        try:
            key = "/".join(report[k] for k in ("source", "reviewer", "study"))
            store.log_unique(IMPORT, key, saved)
        except IntegrityError:
            raise HTTPException(
                409, "Study already saved. Use a new study ID for a revision."
            ) from None
        return saved

    router.include_router(api)
