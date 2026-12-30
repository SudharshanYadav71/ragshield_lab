from pathlib import Path
from typing import Literal

from fastapi import HTTPException
from fastapi.staticfiles import StaticFiles
from sqlalchemy.exc import IntegrityError

from ..feedback.intelligence import intelligence
from ..northstar import TARGET
from ..redteam.engine.orchestrator import replay
from ..redteam.engine.scan_manager import actor
from ..redteam.models import Identifier, Record, Replay
from ..redteam.regression import Options, catalog, evaluate

root = Path(__file__).resolve().parents[3]


class Integration(Record):
    name: Identifier
    mode: Literal["SDK", "REST"]


class Review(Record):
    scan: Identifier
    finding: Identifier
    decision: Literal["accepted", "dismissed"]


class Rules(Record):
    grounding: Literal["required", "citations", "extractive", "quotation"] = "citations"
    block_suspicious_questions: bool = True
    version: Identifier
    sanitizer: Literal["allow", "flag", "remove", "block"]
    hierarchy: bool
    output: Literal["allow", "redact", "review", "block"]


def dashboard(
    router, store, registered, defence, retesters, promptfoo_enabled, northstar=None
):
    def active():
        versions = store.history("policy.activated", 1)
        if versions:
            return defence.policy.model_copy(update=versions[0]["data"])
        return defence.policy

    queue = intelligence(router, store, active, retesters, northstar)
    if northstar and not any(
        e["data"]["name"] == TARGET for e in store.history("integration.created", None)
    ):
        store.log_unique(
            "integration.created", TARGET, {"name": TARGET, "mode": "REST"}
        )

    @router.get("/dashboard")
    async def summary():
        recent = store.recent()
        linked = await northstar.bindings(active()) if northstar else []
        events = store.history()
        research = store.history("research.simulated", 1) if northstar else []
        paired = store.history("research.paired", 1) if northstar else []
        live = store.history("research.live", 1) if northstar else []
        independent = store.history("research.independent", 1) if northstar else []
        followups = store.history("research.followups", 1) if northstar else []
        online = store.history("research.online", 1) if northstar else []
        containment = store.history("research.containment", 1) if northstar else []
        fresh = store.history("research.fresh", 1) if northstar else []
        protected = store.history("research.protected_series", 1) if northstar else []
        guard_review = store.history("research.guard_review", 1) if northstar else []
        guard_local = store.history("research.guard_local", 1) if northstar else []
        recovery = store.history("research.quote_recovery", 1) if northstar else []
        retest = store.history("research.linked_retest", 1) if northstar else []
        employee = store.history("research.employee_study", 1) if northstar else []
        plain = store.history("research.plain_study", 1) if northstar else []
        facts = store.history("research.second_facts", 2) if northstar else []
        fact_review = None
        fact_reference = None
        workplace_pairs = None
        details = None
        public_holds = None
        if northstar:
            from ..research.fact_review import dashboard as summarize_facts
            from ..research.fact_review import published
            from ..research.overblocking import display

            fact_review = summarize_facts(facts)
            public_holds = display(store.history("research.public_holds", 1))
            fact_reference = published()
            try:
                from validation.pairs_review import published as workplace_results

                workplace_pairs = workplace_results()
            except (ImportError, OSError, ValueError, KeyError, TypeError, IndexError):
                # Optional demo archives must not block access to operational data.
                workplace_pairs = {"unavailable": True}
            from validation.two_details import present

            latest = store.history("research.details", 1)
            if latest:
                try:
                    details = present(latest[0]["data"])
                except (ValueError, KeyError, TypeError, IndexError):
                    details = {"unavailable": True}
        guidance = None
        if plain:
            from ..research.release_review import advice

            guidance = advice(plain[0]["data"])
        change = None
        if employee:
            from ..research.release_review import dashboard_change

            change = dashboard_change(employee[0]["data"])
        # Keep the timeline bounded as the number of experiments grows.
        for event in events:
            if event["action"] in (
                "research.simulated",
                "research.paired",
                "research.live",
                "research.independent",
                "research.followups",
                "research.online",
                "research.containment",
                "research.fresh",
                "research.protected_series",
                "research.guard_review",
                "research.guard_local",
                "research.quote_recovery",
                "research.linked_retest",
                "research.employee_study",
                "research.plain_study",
                "research.second_facts",
                "research.details",
                "research.details_selected",
                "research.public_holds",
                "research.sdk_coverage",
                "research.public_verification",
                "research.evaluation_imported",
            ):
                event["data"] = {
                    k: event["data"][k]
                    for k in ("id", "version", "split", "attempts")
                    if k in event["data"]
                }
        hooks = [
            e["data"]
            for e in events
            if e["action"].startswith("defence.") and "action" in e["data"]
        ]
        withheld = sum(h["action"] in ("BLOCK", "REVIEW_REQUIRED") for h in hooks)
        status = {
            "events": len(events),
            "hooks": len(hooks),
            "withheld": withheld,
            "validation": sum(h.get("origin") == "validation" for h in hooks),
            "errors": sum(
                a.outcome == "Error" for s in recent[:10] for a in s.attempts
            ),
        }
        return {
            "simulation_enabled": northstar is not None,
            "simulation": research[0]["data"] if research else None,
            "paired_study": paired[0]["data"] if paired else None,
            "live_study": live[0]["data"] if live else None,
            "independent": independent[0]["data"] if independent else None,
            "followups": followups[0]["data"] if followups else None,
            "online": online[0]["data"] if online else None,
            "containment": containment[0]["data"] if containment else None,
            "fresh": fresh[0]["data"] if fresh else None,
            "protected_series": protected[0]["data"] if protected else None,
            "guard_review": guard_review[0]["data"] if guard_review else None,
            "guard_local": guard_local[0]["data"] if guard_local else None,
            "quote_recovery": recovery[0]["data"] if recovery else None,
            "linked_retest": retest[0]["data"] if retest else None,
            "employee_study": employee[0]["data"] if employee else None,
            "employee_change": change,
            "plain_study": plain[0]["data"] if plain else None,
            "second_facts": facts[0]["data"] if facts else None,
            "fact_review": fact_review,
            "fact_reference": fact_reference,
            "workplace_pairs": workplace_pairs,
            "two_details": details,
            "public_holds": public_holds,
            "plain_guidance": guidance,
            "monitor": status,
            "jobs": northstar.jobs.latest() if northstar else [],
            "intelligence": queue(recent),
            "role": actor.get(),
            "promptfoo_enabled": promptfoo_enabled,
            "policy": active().model_dump(exclude={"sensitive_terms"}),
            "initial_policy": defence.policy.model_dump(
                include=set(Rules.model_fields)
            ),
            "scans": recent,
            "events": events,
            "suites": list(registered),
            "bindings": linked
            + [
                {
                    "name": name,
                    "target": settings.target,
                    "model": settings.model_version,
                    "policy": settings.policy_version,
                    "cases": len(cases),
                    "retest": settings.target in retesters,
                }
                for name, (settings, cases, _) in registered.items()
            ],
            "checks": catalog,
            "integrations": store.history("integration.created", None),
            "versions": store.history("policy.activated"),
            "reviews": store.history("recommendation.reviewed"),
            "experiments": store.history("experiment.compared"),
        }

    @router.post("/integrations")
    def register(item: Integration):
        if any(
            e["data"]["name"] == item.name
            for e in store.history("integration.created", None)
        ):
            raise HTTPException(409, "Application ID already registered")
        try:
            store.log_unique("integration.created", item.name, item.model_dump())
        except IntegrityError:
            raise HTTPException(409, "Application ID already registered") from None
        return item

    @router.post("/recommendations")
    def review(item: Review):
        scan = store.get(item.scan)
        if not scan or not any(
            f.finding_id == item.finding for a in scan.attempts for f in a.findings
        ):
            raise HTTPException(404, "Unknown finding")
        store.log("recommendation.reviewed", item.model_dump())
        return item

    @router.post("/policies")
    def activate(item: Rules):
        if (
            item.version.startswith("trial-")
            or item.version == defence.policy.version
            or any(
                e["data"]["version"] == item.version
                for e in store.history("policy.activated", None)
                + store.history("policy.fixture", None)
            )
        ):
            raise HTTPException(409, "Choose a new policy version")
        try:
            store.log_unique("policy.activated", item.version, item.model_dump())
        except IntegrityError:
            raise HTTPException(409, "Choose a new policy version") from None
        return item

    @router.post("/redteam/regression")
    async def regression(request: Options):
        return store.save(await evaluate(active(), request))

    @router.post("/sample")
    async def sample(strategy: Literal["adaptive", "fixed"] = "adaptive"):
        fixture = Replay.model_validate_json((root / "docs/replay.json").read_bytes())
        return store.save(
            await replay(
                fixture.model_copy(
                    update={
                        "settings": fixture.settings.model_copy(
                            update={"strategy": strategy}
                        )
                    }
                ),
                origin="sample",
            )
        )

    return active


def serve(app):
    folder = root / "frontend/dist"
    if folder.exists():
        app.mount("/", StaticFiles(directory=folder, html=True))
