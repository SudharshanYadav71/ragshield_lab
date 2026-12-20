"""Durable, bounded queue for the local handbook suite only."""

import asyncio
import logging
from time import time
from uuid import uuid4

from fastapi import HTTPException
from sqlalchemy import Column, Integer, String, Table, select, update
from sqlalchemy.exc import IntegrityError

from .northstar import LOCAL
from .redteam.engine.scan_manager import actor, schema

log = logging.getLogger("ragshield.assessments")
jobs = Table(
    "handbook_jobs",
    schema,
    Column("id", String, primary_key=True),
    Column("created", Integer, nullable=False),
    Column("slot", String, unique=True),
    Column("owner", String),
    Column("role", String, nullable=False),
    Column("state", String, nullable=False),
    Column("policy", String, nullable=False),
    Column("revision", String, nullable=False),
    Column("expires", Integer),
    Column("attempts", Integer, nullable=False),
    Column("scan", String),
)


# One queued or running assessment per active policy and catalog. The
# uniqueness constraint also covers multiple submitting API workers.
progress_rows = Table(
    "handbook_progress",
    schema,
    Column("job", String, primary_key=True),
    Column("completed", Integer, nullable=False),
    Column("total", Integer, nullable=False),
)


class AssessmentJobs:
    def __init__(self, store, adapter, active):
        self.store, self.adapter, self.active = store, adapter, active

    async def submit(self):
        rev = (await self.adapter.describe())["revision"]
        version = self.active().version
        jid = uuid4().hex
        try:
            with self.store.engine.begin() as db:
                db.execute(
                    jobs.insert().values(
                        id=jid,
                        created=int(time()),
                        state="Queued",
                        slot=version + "/" + rev,
                        policy=version,
                        revision=rev,
                        attempts=0,
                        role=actor.get(),
                    )
                )
                self.store.log("assessment.queued", {"job": jid, "policy": version}, db)
        except IntegrityError:
            raise HTTPException(
                409, "A matching assessment is already queued or running."
            ) from None
        return {"job": jid}

    def latest(self):
        with self.store.engine.connect() as db:
            return [
                dict(row)
                for row in db.execute(
                    select(
                        jobs.c.id,
                        jobs.c.created,
                        jobs.c.policy,
                        jobs.c.state,
                        jobs.c.scan,
                        jobs.c.attempts,
                        progress_rows.c.completed,
                        progress_rows.c.total,
                    )
                    .select_from(
                        jobs.outerjoin(progress_rows, jobs.c.id == progress_rows.c.job)
                    )
                    .order_by(jobs.c.created.desc(), jobs.c.id.desc())
                    .limit(10)
                ).mappings()
            ]

    def claim(self):
        now = int(time())
        available = (jobs.c.state == "Queued") | (
            (jobs.c.state == "Running") & (jobs.c.expires <= now)
        )
        with self.store.engine.begin() as db:
            row = (
                db.execute(
                    select(jobs).where(available).order_by(jobs.c.created).limit(1)
                )
                .mappings()
                .first()
            )
            if not row:
                return None
            owner = uuid4().hex
            if (
                db.execute(
                    update(jobs)
                    .where(jobs.c.id == row["id"], available)
                    .values(
                        owner=owner,
                        expires=now + 420,
                        state="Running",
                        attempts=jobs.c.attempts + 1,
                    )
                ).rowcount
                != 1
            ):
                return None
            db.execute(progress_rows.delete().where(progress_rows.c.job == row["id"]))
            db.execute(
                progress_rows.insert().values(job=row["id"], completed=0, total=0)
            )
            return dict(row, owner=owner)

    def progress(self, row, count, total):
        if count not in (1, total) and count % 4:
            return
        with self.store.engine.begin() as db:
            owned = select(jobs.c.id).where(
                jobs.c.id == row["id"], jobs.c.owner == row["owner"]
            )
            db.execute(
                update(progress_rows)
                .where(progress_rows.c.job.in_(owned))
                .values(completed=count, total=total)
            )

    def finish(self, row, state, scan=None):
        with self.store.engine.begin() as db:
            if (
                db.execute(
                    update(jobs)
                    .where(jobs.c.id == row["id"], jobs.c.owner == row["owner"])
                    .values(
                        slot=None,
                        owner=None,
                        expires=None,
                        state=state,
                        scan=scan.id if scan else None,
                    )
                ).rowcount
                != 1
            ):
                return
            if scan:
                self.store.save(scan, db)
            self.store.log(
                "assessment.finished",
                {"job": row["id"], "state": state, "scan": scan.id if scan else None},
                db,
            )
            if state != "Complete":
                log.warning("Assessment %s finished with status %s", row["id"], state)

    def cleanup(self):
        with self.store.engine.begin() as db:
            db.execute(
                jobs.delete().where(
                    jobs.c.slot.is_(None), jobs.c.created < int(time()) - 30 * 86400
                )
            )

            db.execute(
                progress_rows.delete().where(
                    ~progress_rows.c.job.in_(select(jobs.c.id))
                )
            )

    async def process(self):
        row = self.claim()
        if not row:
            return False
        marker = actor.set(row["role"])
        try:
            if row["attempts"] >= 2:
                self.finish(row, "Interrupted")
                return True
            policy = self.active()
            if policy.version != row["policy"]:
                self.finish(row, "Policy changed")
                return True
            try:
                scan = await self.adapter.execute(
                    LOCAL,
                    policy,
                    revision_required=row["revision"],
                    progress=lambda done, total: self.progress(row, done, total),
                )
            except HTTPException as exc:
                self.finish(
                    row,
                    "Unavailable" if exc.status_code == 503 else "Check configuration",
                )
            else:
                state = "Incomplete" if scan.metrics["excluded"] else "Complete"
                self.finish(row, state, scan)
        finally:
            actor.reset(marker)
        return True

    async def worker(self):
        cleanup_at = 0
        while True:
            try:
                if time() > cleanup_at:
                    self.cleanup()
                    cleanup_at = time() + 3600
                if not self.adapter.lock.locked() and await self.process():
                    continue
            except Exception as exc:  # noqa: BLE001 - isolate job failures and allow lease recovery
                log.error("Assessment worker error %s", type(exc).__name__)
            await asyncio.sleep(1)
