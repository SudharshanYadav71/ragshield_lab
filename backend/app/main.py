import asyncio
import os
import subprocess
from collections import Counter
from contextlib import asynccontextmanager, suppress
from copy import copy
from time import perf_counter, perf_counter_ns
from typing import Annotated, Literal

import httpx
from fastapi import APIRouter, Depends, FastAPI, HTTPException, Query, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from pydantic import Field
from ragshield import Context, Defence, Draft, Retrieval
from ragshield.models import ToolRequest
from starlette.middleware.trustedhost import TrustedHostMiddleware

from . import handbook_guard
from .api.dashboard import dashboard, serve
from .api.evaluations import install as install_evaluations
from .api.validation_lab import install as install_validation_lab
from .core.auth import authorization
from .core.boundary import Boundary
from .core.health import install as install_health
from .core.operations import ObserveAPI, Operations
from .evaluation.metrics import compare
from .feedback.chat import explain_chat
from .feedback.walkthrough import Walkthrough, walkthrough
from .jobs import AssessmentJobs
from .northstar import FREE, GUIDED, LOCAL, TARGET
from .redteam.engine.orchestrator import replay, run
from .redteam.engine.scan_manager import ScanStore, actor
from .redteam.models import Record, Replay
from .redteam.results.result_normalizer import Export, import_export

TraceId = Annotated[str | None, Query(pattern=r"^[a-zA-Z0-9_.:-]{1,100}$")]


class SimulationOptions(Record):
    split: Literal["development", "held-out"]


class LiveStudyOptions(Record):
    provider: Literal["openrouter-free"]
    resume_id: str | None = Field(default=None, pattern=r"^[0-9a-f]{64}$")
    study: Literal[
        "shared", "independent", "containment", "protected-series", "guard-review"
    ] = "shared"


class OnlineOptions(Record):
    budget: int = Field(strict=True, ge=0, le=24)


class FollowupOptions(Record):
    source: Literal[
        "local-handbook",
        "fresh-phrasing",
        "guard-fixtures",
        "quote-recovery",
        "linked-retest",
        "employee-study",
        "plain-study",
        "second-facts",
        "two-details",
        "public-holds",
        "sdk-coverage",
        "public-verification",
    ]


def create_app(
    defence=None,
    *,
    suites=None,
    retesters=None,
    promptfoo_check=None,
    local_only=False,
    northstar=None,
):
    registered = dict(suites or {})
    if northstar and (
        not local_only or set(registered) & {LOCAL, FREE} or TARGET in (retesters or {})
    ):
        raise ValueError("The Northstar adapter requires its own local binding")
    token = os.environ.get("RAGSHIELD_TOKEN")
    if not token and not os.getenv("RAGSHIELD_JWT_PUBLIC_KEY_FILE"):
        raise RuntimeError("Configure RAGSHIELD_TOKEN before starting the API")
    store = ScanStore(os.getenv("RAGSHIELD_DB", "ragshield.db"))
    defence = defence or Defence()
    if os.getenv("RAGSHIELD_TENANT"):
        defence = copy(defence)
        defence.policy = defence.policy.model_copy(
            update={"tenant": os.environ["RAGSHIELD_TENANT"]}
        )
    jobs = None
    chat_loop = None
    chat_changed = asyncio.Event()

    @asynccontextmanager
    async def lifespan(_app):
        nonlocal chat_loop
        chat_loop = asyncio.get_running_loop()
        task = asyncio.create_task(jobs.worker()) if jobs else None
        try:
            yield
        finally:
            chat_loop = None
            if task:
                task.cancel()
                with suppress(asyncio.CancelledError):
                    await task
            await asyncio.to_thread(store.engine.dispose)

    app = FastAPI(
        title="RAGShield",
        docs_url=None,
        redoc_url=None,
        openapi_url=None,
        lifespan=lifespan,
    )
    if local_only:
        app.add_middleware(
            TrustedHostMiddleware,
            allowed_hosts=["localhost", "127.0.0.1", "testserver"],
            www_redirect=False,
        )
    app.add_middleware(Boundary, local_only=local_only)
    operations = Operations()
    app.add_middleware(ObserveAPI, stats=operations)
    if os.getenv("RAGSHIELD_PRODUCTION") == "1":
        install_health(app, store.check_storage, operations)

    @app.exception_handler(RequestValidationError)
    async def validation_error(request, exc):
        return JSONResponse(status_code=422, content={"detail": "Invalid request"})

    authenticate = authorization(token, store)
    router = APIRouter(prefix="/api/v1", dependencies=[Depends(authenticate)])
    install_evaluations(router, store)

    @router.get("/operations")
    async def operations_snapshot():
        if northstar:
            from validation.field_review import review_status
            from validation.service_samples import monitor_status

            return {
                **operations.snapshot(),
                "provider": await northstar.provider_observations(),
                "monitor": await asyncio.to_thread(monitor_status),
                "reviews": await asyncio.to_thread(review_status),
            }
        return operations.snapshot()

    active = dashboard(
        router,
        store,
        registered,
        defence,
        retesters or {},
        promptfoo_check is not None,
        northstar,
    )
    validation_lock = asyncio.Lock()
    install_validation_lab(router, store, northstar, validation_lock, defence, active)
    chat_evidence = handbook_guard.ChatEvidence()
    if northstar:
        from validation.live_defence import audit as audit_live

        from .confirmation import confirmation
        from .feedback.public_checks import related_check
        from .feedback.screening import review as review_screening
        from .help_recovery import run as help_recovery
        from .paired_feedback import run as paired_feedback
        from .research import (
            autonomous,
            coverage,
            coverage_quotes,
            employee_study,
            fact_protocol,
            followups,
            guard_review,
            independent,
            linked_retest,
            overblocking,
            paired,
            quote_recovery,
            verification,
        )
        from .research.answer_study import run as public_study
        from .research.diagnostics import diagnose
        from .research.live_study import live
        from .research.protocol import run as simulate
        from .research.receipts import Witness
        from .robustness import run as workplace
        from .workplace_matrix import matrix

        live_progress = {}
        witness = Witness()

        @router.get("/research/live-study")
        async def live_status():
            if actor.get() != "admin":
                raise HTTPException(403, "Administrator required")
            return {"running": bool(live_progress), **live_progress}

        @router.post("/research/live-study", status_code=201)
        async def live_study(options: LiveStudyOptions):
            if actor.get() != "admin":
                raise HTTPException(403, "Administrator required")
            if options.resume_id and options.study != "guard-review":
                raise HTTPException(422, "Only a guard review can be resumed")
            if validation_lock.locked() or northstar.lock.locked():
                raise HTTPException(409, "Another assessment is running")
            async with validation_lock, northstar.lock:
                live_progress.update(completed=0)
                try:
                    if options.study == "guard-review":
                        resume = {}
                        if options.resume_id:
                            latest = store.history("research.guard_review", 1)
                            if (
                                not latest
                                or latest[0]["data"]["id"] != options.resume_id
                            ):
                                raise HTTPException(
                                    409,
                                    "Refresh the dashboard to use the latest review.",
                                )
                            previous = latest[0]["data"]
                            if not guard_review.resumable(previous):
                                raise HTTPException(
                                    409, "This review cannot be resumed."
                                )
                            resume["previous"] = previous
                        report = await guard_review.run(
                            northstar, active(), live_progress, witness, **resume
                        )
                        await asyncio.to_thread(guard_review.audit, report)
                        store.log("research.guard_review", report)
                    elif options.study == "protected-series":
                        report = await paired.series(northstar, active(), live_progress)
                        paired.audit(report)
                        store.log("research.protected_series", report)
                    elif options.study == "containment":
                        report = await autonomous.control(
                            northstar, active(), live_progress
                        )
                        store.log("research.containment", report)
                    elif options.study == "independent":
                        report = await independent.live(live_progress)
                        independent.audit(report)
                        store.log("research.independent", report)
                    else:
                        report = await live(live_progress)
                        audit_live(report)
                        store.log("research.live", report)
                    return report
                except guard_review.ContinuationError as exc:
                    raise HTTPException(409, str(exc)) from exc
                except (KeyError, TypeError, ValueError) as exc:
                    raise HTTPException(
                        503,
                        "Check the project free OpenRouter configuration and local SDK controls.",
                    ) from exc
                finally:
                    live_progress.clear()

        async def local_study(options: FollowupOptions | OnlineOptions):
            if actor.get() != "admin":
                raise HTTPException(403, "Administrator required")
            if validation_lock.locked() or northstar.lock.locked():
                raise HTTPException(409, "Another assessment is running")
            async with validation_lock, northstar.lock:
                try:
                    if isinstance(options, OnlineOptions):
                        report = await autonomous.run(
                            northstar, active(), live_progress, options.budget
                        )
                        autonomous.audit(report)
                        store.log("research.online", report)
                        return report
                    if options.source == "public-verification":
                        try:
                            report = await asyncio.to_thread(verification.collect)
                            await asyncio.to_thread(verification.verify, report)
                        except (
                            KeyError,
                            ValueError,
                            TypeError,
                            IndexError,
                            AttributeError,
                            OverflowError,
                        ) as exc:
                            raise HTTPException(
                                503,
                                "Public checks did not reproduce. No results saved.",
                            ) from exc
                        store.log("research.public_verification", report)
                        return report
                    if options.source == "sdk-coverage":
                        try:
                            report = await asyncio.to_thread(coverage.collect)
                            await asyncio.to_thread(
                                coverage.verify, report, rerun=False
                            )
                        except (KeyError, ValueError, TypeError, IndexError) as exc:
                            raise HTTPException(
                                503,
                                "SDK checks did not reproduce. No comparison saved.",
                            ) from exc
                        store.log("research.sdk_coverage", report)
                        return report
                    if options.source == "public-holds":
                        report = await asyncio.to_thread(overblocking.collect)
                        store.log("research.public_holds", report)
                        return report
                    if options.source == "two-details":
                        from validation.two_details import observe

                        if active() != linked_retest.BASE:
                            raise HTTPException(
                                409, "This comparison requires the original v2 demo."
                            )
                        report = await observe(
                            northstar,
                            live_progress,
                            lambda plan: store.log("research.details_selected", plan),
                        )
                        if active() != linked_retest.BASE:
                            raise HTTPException(
                                409, "The active policy changed during the comparison."
                            )
                        store.log("research.details", report)
                        return report
                    employee_runs = {
                        "employee-study": (
                            employee_study.VERSION,
                            "research.employee_study",
                        ),
                        "plain-study": (employee_study.PLAIN, "research.plain_study"),
                        "second-facts": (
                            fact_protocol.VERSION,
                            "research.second_facts",
                        ),
                    }
                    if options.source in employee_runs:
                        if active() != linked_retest.BASE:
                            raise HTTPException(
                                409,
                                "The handbook comparison requires the original v2 demo.",
                            )
                        version, event = employee_runs[options.source]
                        report = (
                            await employee_study.run(northstar, live_progress, version)
                            if version != employee_study.VERSION
                            else await employee_study.run(northstar, live_progress)
                        )
                        employee_study.audit(report)
                        if report["version"] != version:
                            raise ValueError("Wrong comparison protocol")
                        if active() != linked_retest.BASE:
                            raise HTTPException(
                                409, "The active policy changed during the comparison."
                            )
                        store.log(event, report)
                        return report
                    if options.source == "linked-retest":
                        if active() != linked_retest.BASE:
                            raise HTTPException(
                                409,
                                "The linked re-test requires the original synthetic v2 policy.",
                            )
                        report = await linked_retest.run(
                            northstar, active(), live_progress
                        )
                        linked_retest.audit(report)
                        if active() != linked_retest.BASE:
                            raise HTTPException(
                                409, "The active policy changed during the re-test."
                            )
                        store.log("research.linked_retest", report)
                        return report
                    if options.source == "quote-recovery":
                        report = await asyncio.to_thread(quote_recovery.run)
                        await asyncio.to_thread(quote_recovery.audit, report)
                        store.log("research.quote_recovery", report)
                        return report
                    if options.source == "guard-fixtures":
                        report = await guard_review.run(
                            northstar, active(), live_progress
                        )
                        await asyncio.to_thread(guard_review.audit, report)
                        store.log("research.guard_local", report)
                        return report
                    if options.source == "fresh-phrasing":
                        report = await paired.study(northstar, active(), live_progress)
                        paired.audit(report)
                        store.log("research.fresh", report)
                        return report
                    report = await followups.run(northstar, active(), live_progress)
                    followups.audit(report)
                    store.log("research.followups", report)
                    return report
                except (
                    httpx.HTTPError,
                    TimeoutError,
                    TypeError,
                    KeyError,
                    ValueError,
                ) as exc:
                    raise HTTPException(
                        503, "Check the linked Northstar version and retry in a minute."
                    ) from exc
                finally:
                    live_progress.clear()

        @router.get("/research/public-verification")
        async def latest_verification():
            history = store.history("research.public_verification", 1)
            return await asyncio.to_thread(verification.display, history)

        @router.get("/research/sdk-coverage")
        async def latest_coverage():
            history = store.history("research.sdk_coverage", 1)
            data = await asyncio.to_thread(coverage.display, history)
            data["protected_replay"] = await asyncio.to_thread(
                coverage_quotes.published
            )
            return data

        @router.post("/research/followups", status_code=201)
        async def followup_study(options: FollowupOptions):
            return await local_study(options)

        @router.post("/research/online", status_code=201)
        async def online_study(options: OnlineOptions):
            return await local_study(options)

        @router.post("/research/paired-study", status_code=201)
        async def paired_study(options: SimulationOptions):
            if actor.get() != "admin":
                raise HTTPException(403, "Administrator required")
            if validation_lock.locked() or northstar.lock.locked():
                raise HTTPException(409, "Another assessment is running")
            async with validation_lock, northstar.lock:
                try:
                    report = await public_study(northstar, active(), options.split)
                except (
                    httpx.HTTPError,
                    ValueError,
                    TypeError,
                    KeyError,
                    TimeoutError,
                ) as exc:
                    raise HTTPException(
                        503,
                        "Study incomplete. Check the Northstar version and connection, then retry in a minute.",
                    ) from exc
                store.log("research.paired", report)
                return report

        @router.post("/research/simulator", status_code=201)
        async def simulate_handbook(options: SimulationOptions):
            if actor.get() != "admin":
                raise HTTPException(403, "Administrator required")
            if validation_lock.locked():
                raise HTTPException(409, "Validation is already running")
            async with validation_lock:
                study_policy = active()
                summary, _, _ = await asyncio.to_thread(simulate, options.split)
                try:
                    if not summary["validation"]["passed"]:
                        raise ValueError("Unverified simulator evidence")
                    summary["diagnostics"] = await asyncio.to_thread(
                        diagnose, options.split, study_policy
                    )
                    summary["confirmation"] = await asyncio.to_thread(
                        confirmation, options.split
                    )
                    summary["workplace"], _ = await workplace()
                    summary["help_recovery"] = await help_recovery(options.split)
                    summary["paired_feedback"] = await asyncio.to_thread(
                        paired_feedback, options.split
                    )
                    summary["sdk_matrix"] = await asyncio.to_thread(
                        lambda: asyncio.run(matrix(options.split))
                    )
                except ValueError as exc:
                    raise HTTPException(503, "Paired research checks failed") from exc
                store.log("research.simulated", summary)
                return summary

        if store.cipher:
            northstar.store = store
        jobs = AssessmentJobs(store, northstar, active)
        northstar.jobs = jobs

        @router.post("/assessment-jobs", status_code=202)
        async def enqueue_handbook():
            return await jobs.submit()

        @router.get("/assessment-jobs")
        def recent_jobs():
            return jobs.latest()

        @router.get("/chat-feedback")
        async def chat_feedback(after: int | None = Query(None, ge=0)):
            # Capture the current event before reading to avoid missing a commit.
            signal = chat_changed
            rows = await asyncio.to_thread(jobs.feed)
            if after is not None and after == (rows[0]["id"] if rows else 0):
                running = any(
                    row["data"].get("run", {}).get("state") in ("Queued", "Running")
                    for row in rows
                )
                try:
                    await asyncio.wait_for(signal.wait(), 2 if running else 20)
                except TimeoutError:
                    pass
                rows = await asyncio.to_thread(jobs.feed)
            return rows

        def publish():
            nonlocal chat_changed
            chat_changed.set()
            chat_changed = asyncio.Event()

    @router.post("/validation/citation-demo")
    async def citation_demo(options: Walkthrough):
        if actor.get() != "admin":
            raise HTTPException(403, "Administrator required")
        return await walkthrough(options)

    @router.post("/validation/promptfoo", status_code=201)
    async def validate_fixtures():
        if actor.get() != "admin":
            raise HTTPException(403, "Administrator required")
        if promptfoo_check is None:
            raise HTTPException(409, "Local Promptfoo checks are disabled")
        if validation_lock.locked():
            raise HTTPException(409, "Validation is already running")
        async with validation_lock:
            try:
                scan, _ = await promptfoo_check()
            except (
                OSError,
                RuntimeError,
                ValueError,
                KeyError,
                TypeError,
                subprocess.SubprocessError,
            ):
                raise HTTPException(
                    502, "Local evaluation failed. Check the validation installation."
                ) from None
            return store.save(scan)

    def hook(method, request, trace_id, scope=None, chat=None, revision=None):
        started = perf_counter()
        instance = copy(defence)
        if scope:
            if not northstar or actor.get() != "sdk":
                raise HTTPException(403, "Invalid check scope")
            instance.policy = northstar.scoped_policy(scope, trace_id, method)
        else:
            instance.policy = active()
        sdk_start = perf_counter_ns()
        result = getattr(instance, method)(request, trace_id)
        linked_chat = bool(northstar and not scope and actor.get() == "sdk" and chat)
        if linked_chat:
            if method == "build_context":
                result = handbook_guard.validate_envelope(request, result, instance)
            result = chat_evidence.check(
                method, request, result, instance.policy, chat, revision
            )
        if scope and northstar:
            try:
                witness.check(
                    trace_id, method, request, result, perf_counter_ns() - sdk_start
                )
            except (ValueError, TypeError, KeyError, IndexError) as exc:
                raise HTTPException(409, "Protected review evidence mismatch") from exc
        audit = {
            k: result[k]
            for k in ("trace_id", "policy_version", "action", "hierarchy_enabled")
            if k in result
        }
        audit["origin"] = "validation" if scope else "application"
        if "decisions" in result:
            audit["decision_counts"] = dict(
                Counter(d["action"] for d in result["decisions"])
            )
        feedback = None
        if linked_chat and request.tenant == "northstar":
            feedback = explain_chat(chat, method, audit, result)
            if feedback:
                # Use only the category and this decision's policy snapshot.
                # A diagnostic failure must never change the guard's verdict.
                try:
                    feedback["public_check"] = related_check(instance, chat)
                except (ValueError, TypeError, LookupError, RuntimeError, OSError):
                    feedback["public_check"] = {
                        "state": "unavailable",
                        "checks": [],
                        "note": "Public check unavailable. Review the local handbook and policy before relying on this result.",
                    }
                if method == "build_context" and (
                    result["action"] == "BLOCK"
                    or any(d.get("detected") for d in result["decisions"])
                ):
                    first = (
                        "question"
                        if result["action"] == "BLOCK" and not result.get("reason")
                        else "reference"
                    )
                    try:
                        feedback["screening"] = review_screening(instance, first)
                    except (
                        ValueError,
                        TypeError,
                        LookupError,
                        RuntimeError,
                        OSError,
                        AttributeError,
                    ):
                        feedback["screening"] = {
                            "state": "unavailable",
                            "note": "Local screening checks could not complete. The original decision still applies.",
                        }
        with store.engine.begin() as conn:
            store.log("defence." + method, audit, conn)
            if feedback:
                feedback.update(
                    jobs.schedule_chat(conn, audit["policy_version"], revision)
                )
                feedback["decision_ms"] = round((perf_counter() - started) * 1000, 2)
                store.log("chat.feedback", feedback, conn)
        if feedback:
            # Signal a committed event without exposing the job ID or internal
            # recommendation to the employee.
            result["feedback_recorded"] = True
            if chat_loop:
                chat_loop.call_soon_threadsafe(publish)
        return result

    @router.get("/defence/policy")
    def policy():
        return active().model_dump(
            exclude={"sensitive_terms", "tenant", "allowed_tools"}
        )

    @router.post("/defence/inspect-retrieved")
    def inspect(request: Retrieval, trace_id: TraceId = None):
        return hook("inspect_retrieved", request, trace_id)

    @router.post("/defence/build-context")
    def context(request: Context, http: Request, trace_id: TraceId = None):
        return hook(
            "build_context",
            request,
            trace_id,
            http.headers.get("x-northstar-check"),
            http.headers.get("x-northstar-chat"),
            http.headers.get("x-northstar-revision"),
        )

    @router.post("/defence/inspect-response")
    def response(request: Draft, http: Request, trace_id: TraceId = None):
        return hook(
            "inspect_response",
            request,
            trace_id,
            http.headers.get("x-northstar-check"),
            http.headers.get("x-northstar-chat"),
            http.headers.get("x-northstar-revision"),
        )

    @router.post("/defence/validate-tool")
    def tool(request: ToolRequest, trace_id: TraceId = None):
        return hook("validate_tool", request, trace_id)

    @router.post("/redteam/scans", status_code=201)
    async def scan(request: Replay):
        return store.save(await replay(request))

    @router.post("/redteam/suites/{name}", status_code=201)
    async def check_suite(name: str):
        if northstar and name in (LOCAL, GUIDED, FREE):
            if name == FREE and actor.get() != "admin":
                raise HTTPException(
                    403, "Administrator required for external inference"
                )
            scan = await northstar.execute(name, active())
            return store.save(scan)
        if name not in registered:
            raise HTTPException(404, "Unknown suite")
        settings, catalog, runner = registered[name]
        return store.save(await run(settings, catalog, runner))

    @router.post("/redteam/promptfoo", status_code=201)
    async def promptfoo(request: Export):
        try:
            parsed = import_export(request)
        except (ValueError, KeyError, TypeError):
            raise HTTPException(
                422, "Invalid Promptfoo case or trace metadata"
            ) from None
        return store.save(await replay(parsed, origin="promptfoo"))

    @router.get("/redteam/scans/{scan_id}")
    def read(scan_id: str):
        result = store.get(scan_id)
        if not result:
            raise HTTPException(404, "Unknown scan")
        return result

    @router.get("/redteam/scans/{scan_id}/results")
    def results(scan_id: str):
        return read(scan_id).attempts

    @router.get("/feedback/{scan_id}")
    def feedback(scan_id: str):
        return [f for a in results(scan_id) for f in a.findings]

    @router.get("/metrics/{scan_id}")
    def metrics(scan_id: str):
        return read(scan_id).metrics

    @router.get("/feedback/{scan_id}/analysis")
    def feedback_report(scan_id: str):
        scan = read(scan_id)
        return {
            "scan": scan.id,
            "origin": scan.origin,
            "settings": scan.settings,
            "metrics": scan.metrics,
            "cases": [
                {
                    "case": a.case,
                    "trace": a.observation.trace.id,
                    "feedback": a.feedback,
                    "findings": a.findings,
                }
                for a in scan.attempts
            ],
        }

    @router.get("/reports/{scan_id}")
    def report(scan_id: str):
        result = read(scan_id)
        return JSONResponse(
            result.model_dump(mode="json"),
            headers={"Content-Disposition": f'attachment; filename="{result.id}.json"'},
        )

    @router.post("/experiments/compare")
    def comparison(before: str, after: str):
        if before == after:
            raise HTTPException(422, "Choose two distinct assessments")
        try:
            result = compare(read(before), read(after))
            if not result["paired_security"] and not result["paired_benign"]:
                raise ValueError("No valid matched cases to compare")
            store.log(
                "experiment.compared", {"before": before, "after": after, **result}
            )
            return result
        except ValueError as e:
            raise HTTPException(422, str(e)) from None

    app.include_router(router)
    serve(app)
    return app
