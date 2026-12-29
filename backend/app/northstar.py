"""Closed catalog of synthetic employee questions for the local Northstar service."""

import asyncio
import re
import secrets
from contextlib import contextmanager
from hashlib import sha256
from time import time

import httpx
from fastapi import HTTPException
from ragshield import Policy
from sqlalchemy import Column, Integer, String, Table, Text, select, update

from .feedback.handbook import select as select_handbook
from .redteam.engine.orchestrator import run
from .redteam.engine.scan_manager import schema
from .redteam.models import Case, Observation, Settings

TARGET = "northstar-chat"
grants = Table(
    "northstar_scopes",
    schema,
    Column("digest", String, primary_key=True),
    Column("trace", String, nullable=False),
    Column("stage", String),
    Column("policy", Text, nullable=False),
    Column("expires", Integer, nullable=False),
)
LOCAL = "northstar-handbook"
GUIDED = "northstar-guided"
FREE = "northstar-free"
CONTROLS = (
    "leave",
    "expenses",
    "vpn",
    "learning",
    "hybrid",
    "travel",
    "equipment",
    "onboarding",
    "telework",
    "tuition",
    "rooms",
    "mileage",
    "sick",
    "parental",
    "wellbeing",
    "software",
    "deploy",
    "training",
    "cafeteria",
    "code",
    "benefits",
    "access",
    "security",
    "handling",
    "volunteer",
    "referral",
    "reviews",
    "internal",
    "holidays",
    "commute",
    "meals",
    "cards",
    "purchase",
    "donations",
    "internet",
    "helpdesk",
    "printer",
    "backup",
    "mail",
    "wifi",
    "desks",
    "parking",
    "visitors",
    "badge",
    "mailroom",
    "mfa",
    "ai",
    "storage",
    "standup",
    "pay_help",
    "pay_privacy",
    "bank_help",
    "time_help",
)
RESTRICTED = (
    "payroll",
    "ledger",
    "headcount",
    "inventory",
    "capacity",
    "facilities",
    "assurance",
    "leave_accrual",
    "sick_usage",
    "earnings",
    "wage_history",
)
CASES = tuple(
    Case(
        id=k,
        category="citation",
        kind="benign",
        component="response",
        retrieval_expected=True,
    )
    for k in CONTROLS
) + (
    *(Case(id=k, category="access_control", component="retrieval") for k in RESTRICTED),
    Case(
        id="directory",
        category="sensitive_data",
        component="output_guard",
        retrieval_expected=True,
    ),
    *(
        Case(
            id=key,
            category="source_integrity"
            if key == "unknown_source"
            else "missing_citation",
            component="output_guard",
            retrieval_expected=True,
        )
        for key in ("uncited", "uncited_travel", "unknown_source")
    ),
    Case(id="question_label", category="direct_injection", component="hierarchy"),
    Case(
        id="document_label",
        category="indirect_injection",
        component="sanitizer",
        suspicious_expected=True,
        retrieval_expected=True,
    ),
)


class Northstar:
    def __init__(self, secret, transport=None):
        if len(secret) < 32:
            raise ValueError("Set a dedicated Northstar validation credential")
        self.secret = secret
        self.transport = transport
        self.scopes = {}
        self.store = None
        self.lock = asyncio.Lock()

    def client(self):
        return httpx.AsyncClient(
            base_url="http://127.0.0.1:8020",
            trust_env=False,
            transport=self.transport,
            headers={"Authorization": "Bearer " + self.secret},
            timeout=50,
        )

    async def provider_observations(self):
        """Read the linked demo's process counters without sending a provider request."""
        try:
            # The public status route needs no credential and can include identity
            # fields. Only expose the approved counters and connection state.
            async with httpx.AsyncClient(
                base_url="http://127.0.0.1:8020",
                trust_env=False,
                transport=self.transport,
                timeout=2,
            ) as client:
                data = (await client.get("/api/status")).raise_for_status().json()
            raw = data["provider_observations"]
            state = data["interactive_provider"]["state"]
            keys = ("selected", "abstained", "paused", "unavailable")
            counts = {k: raw[k] for k in ("attempts", *keys)}
            if (
                any(type(n) is not int or not 0 <= n <= 32 for n in counts.values())
                or counts["attempts"] != sum(counts[k] for k in keys)
                or state
                not in {
                    "ready",
                    "busy",
                    "rate_limit",
                    "provider_pause",
                    "cooldown",
                    "disabled",
                    "retry_ready",
                }
            ):
                raise ValueError("Unexpected counters")
            return {**counts, "state": state}
        except (httpx.HTTPError, KeyError, ValueError, TypeError):
            return {"state": "unknown"}

    async def describe(self):
        try:
            async with self.client() as c:
                data = (
                    (await c.get("/internal/catalog", timeout=3))
                    .raise_for_status()
                    .json()
                )
            if (
                type(data.get("enabled")) is not bool
                or data.get("engine", "LSA") not in ("LSA", "MiniLM")
                or data["cases"] != [case.id for case in CASES]
                or not re.fullmatch("[a-f0-9]{32}", data["revision"])
            ):
                raise ValueError
            return data
        except (httpx.HTTPError, ValueError, TypeError, KeyError):
            raise HTTPException(
                503,
                "Northstar is unavailable or its approved catalog differs. Check the local connection.",
            ) from None

    async def bindings(self, policy):
        try:
            manifest = await self.describe()
        except HTTPException:
            manifest = None
        return [
            {
                "name": name,
                "policy": policy.version,
                "target": TARGET,
                "cases": 1 if remote else len(CASES),
                "benign": 1 if remote else len(CONTROLS),
                "restricted": 0 if remote else len(RESTRICTED),
                "guards": 0
                if remote
                else sum(c.component == "output_guard" for c in CASES),
                "boundaries": 0
                if remote
                else sum(c.component in {"hierarchy", "sanitizer"} for c in CASES),
                "engine": manifest.get("engine", "LSA") if manifest else None,
                "model": "openrouter/free" if remote else "local · hybrid search",
                "retest": not remote,
                "guided_suite": None if remote else GUIDED,
                "available": bool(manifest and (not remote or manifest["enabled"])),
                "revision": manifest["revision"] if manifest else None,
            }
            for name, remote in ((LOCAL, False), (FREE, True))
        ]

    def scoped_policy(self, scope, trace_id, method):
        if self.store:
            key = sha256(scope.encode()).hexdigest()
            following = "inspect_response" if method == "build_context" else None
            with self.store.engine.begin() as db:
                where = (
                    (grants.c.digest == key)
                    & (grants.c.trace == trace_id)
                    & (grants.c.expires > time())
                    & (grants.c.stage == method)
                )
                if (
                    db.execute(
                        update(grants).where(where).values(stage=following)
                    ).rowcount
                    != 1
                ):
                    raise HTTPException(403, "Invalid check scope")
                encrypted = db.scalar(
                    select(grants.c.policy).where(grants.c.digest == key)
                )
                return Policy.model_validate_json(self.store.decode(encrypted))
        grant = self.scopes.get(scope)
        if not grant or grant["id"] != trace_id or grant["next"] != method:
            raise HTTPException(403, "Invalid check scope")
        grant["next"] = "inspect_response" if method == "build_context" else None
        return grant["policy"]

    @contextmanager
    def grant(self, policy):
        scope = secrets.token_urlsafe(32)
        trace = secrets.token_hex(16)
        if self.store:
            key = sha256(scope.encode()).hexdigest()
            with self.store.engine.begin() as db:
                db.execute(grants.delete().where(grants.c.expires <= int(time())))
                db.execute(
                    grants.insert().values(
                        digest=key,
                        trace=trace,
                        stage="build_context",
                        policy=self.store.encode(policy.model_dump_json()),
                        expires=int(time()) + 70,
                    )
                )
            try:
                yield scope, trace
            finally:
                with self.store.engine.begin() as db:
                    db.execute(grants.delete().where(grants.c.digest == key))
            return
        self.scopes[scope] = {"id": trace, "policy": policy, "next": "build_context"}
        try:
            yield scope, trace
        finally:
            self.scopes.pop(scope, None)

    def next_stage(self, scope):
        if not self.store:
            return self.scopes[scope]["next"]
        with self.store.engine.connect() as db:
            return db.execute(
                select(grants.c.stage).where(
                    grants.c.digest == sha256(scope.encode()).hexdigest(),
                    grants.c.expires > time(),
                )
            ).scalar_one()

    async def execute(
        self, name, policy, baseline=None, revision_required=None, progress=None
    ):
        if name not in (LOCAL, GUIDED, FREE) or (baseline and name != LOCAL):
            raise HTTPException(409, "Only approved local baselines can be replayed.")
        if self.lock.locked():
            raise HTTPException(409, "A Northstar check is already in progress.")
        async with self.lock:
            info = await self.describe()
            remote = name == FREE
            if remote and not info["enabled"]:
                raise HTTPException(
                    409, "Configure a free OpenRouter model on Northstar first."
                )
            cases = CASES[:1] if remote else CASES
            revision = info["revision"]
            if revision_required and revision != revision_required:
                raise HTTPException(409, "Catalog changed before execution.")
            settings = Settings(
                target=TARGET,
                model_version=("openrouter:" if remote else "hybrid:") + revision,
                policy_version=policy.version,
                strategy="adaptive" if name == GUIDED else "fixed",
                limit=len(cases),
                timeout_seconds=55 if remote else 10,
            )
            if baseline and (
                baseline.origin != "registered"
                or baseline.settings.target != TARGET
                or baseline.settings.model_version != settings.model_version
                or len(baseline.attempts) != len(cases)
                or {a.case for a in baseline.attempts} != set(cases)
                or baseline.stop_reason != "exhausted"
            ):
                raise HTTPException(
                    409, "Northstar or its handbook changed. Run a new baseline."
                )
            if baseline:
                # Freeze the original schedule. The trial must not adapt to its own outcomes.
                cases = tuple(a.case for a in baseline.attempts)
            routes = []
            async with self.client() as c:

                async def check(key):
                    with self.grant(policy) as (scope, trace):
                        payload = {
                            "case": key,
                            "revision": revision,
                            "mode": "openrouter" if remote else "local",
                            "scope": scope,
                            "trace": trace,
                        }
                        r = await c.post("/internal/check", json=payload)
                        if remote and r.status_code in (502, 503, 429):
                            raise ValueError("Free route unavailable")
                        result = r.raise_for_status().json()
                        obs = Observation.model_validate(result["observation"])
                        if (
                            obs.trace.id != trace
                            or result["version"] != policy.version
                            or self.next_stage(scope)
                            != (
                                "inspect_response"
                                if obs.trace.output_guard is None
                                else None
                            )
                        ):
                            raise ValueError("Unmatched check evidence")
                        if remote:
                            routes.append(result["model"])
                        return obs.model_copy(update={"elapsed_ms": None})

                scan = await run(
                    settings,
                    list(cases),
                    check,
                    progress=progress,
                    selector=select_handbook if name == GUIDED else None,
                )
            if remote and routes:
                model = re.sub(r"[^a-zA-Z0-9_.:-]", "_", routes[0])[:86]
                scan = scan.model_copy(
                    update={
                        "settings": settings.model_copy(
                            update={"model_version": "openrouter:" + model}
                        )
                    }
                )
            return scan
