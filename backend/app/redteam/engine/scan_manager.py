import json
import os
from contextlib import contextmanager
from contextvars import ContextVar
from datetime import UTC, datetime
from hashlib import sha256
from time import time
from uuid import uuid4

from cryptography.fernet import Fernet, InvalidToken
from sqlalchemy import (
    Column,
    Integer,
    MetaData,
    String,
    Table,
    Text,
    create_engine,
    select,
)
from sqlalchemy.exc import IntegrityError
from sqlalchemy.pool import NullPool

from ..feedback.explain import explain
from ..models import Scan

actor = ContextVar("actor", default="system")
schema = MetaData()
reservations = Table(
    "unique_event_keys", schema, Column("digest", String, primary_key=True)
)
leases = Table(
    "trial_leases",
    schema,
    Column("finding", String, primary_key=True),
    Column("owner", String, nullable=False),
    Column("expires", Integer, nullable=False),
)


class TrialBusy(Exception):
    """Another worker has claimed or completed this trial."""


transitions = Table(
    "intelligence_steps",
    schema,
    Column("finding", String, primary_key=True),
    Column("step", String, primary_key=True),
)
nonces = Table(
    "sdk_nonces",
    schema,
    Column("nonce", String, primary_key=True),
    Column("expires", Integer, nullable=False),
)
scans = Table(
    "scans",
    schema,
    Column("id", String, primary_key=True),
    Column("body", Text, nullable=False),
)
events = Table(
    "audit_logs",
    schema,
    Column("id", Integer, primary_key=True),
    Column("time", String),
    Column("role", String),
    Column("action", String),
    Column("body", Text),
)


class ScanStore:
    def __init__(self, path):
        key = os.getenv("RAGSHIELD_DATA_KEY")
        self.cipher = Fernet(key.encode()) if key else None
        if os.getenv("RAGSHIELD_PRODUCTION") == "1" and not self.cipher:
            raise RuntimeError("RAGSHIELD_DATA_KEY is required")
        if str(path).startswith("postgresql+psycopg://"):
            self.engine = create_engine(
                path,
                pool_pre_ping=True,
                pool_timeout=5,
                connect_args={"connect_timeout": 5},
            )
        else:
            self.engine = create_engine(
                f"sqlite:///{path}",
                **({"poolclass": NullPool} if str(path).endswith(".db") else {}),
            )
        schema.create_all(self.engine)
        if os.getenv("RAGSHIELD_PRODUCTION") == "1":
            try:
                self.check_storage()
            except InvalidToken:
                self.engine.dispose()
                raise RuntimeError(
                    "Cannot read encrypted application records with the configured data key"
                ) from None

    def check_storage(self):
        """Read one persisted sample per record type without modifying it."""
        with self.engine.connect() as db:
            if db.dialect.name == "postgresql":
                db.exec_driver_sql("SET LOCAL statement_timeout = '1500ms'")
                if (
                    db.exec_driver_sql("SHOW transaction_read_only").scalar_one()
                    != "off"
                ):
                    raise RuntimeError("The configured database is read-only")
            for table in (scans, events):
                row = db.execute(
                    select(table.c.body).order_by(table.c.id).limit(1)
                ).first()
                if row is not None:
                    self.decode(row.body)

    def encode(self, body):
        return self.cipher.encrypt(body.encode()).decode() if self.cipher else body

    def claim_nonce(self, nonce, now):
        try:
            with self.engine.begin() as db:
                db.execute(nonces.delete().where(nonces.c.expires < now))
                db.execute(nonces.insert().values(nonce=nonce, expires=now + 121))
            return True
        except IntegrityError:
            return False

    def decode(self, body):
        return self.cipher.decrypt(body.encode()).decode() if self.cipher else body

    def read_scan(self, body):
        scan = Scan.model_validate_json(self.decode(body))
        if all(a.feedback for a in scan.attempts):
            return scan
        attempts = tuple(
            a
            if a.feedback
            else a.model_copy(
                update={
                    "feedback": explain(a.case, a.observation, a.outcome, a.findings)
                }
            )
            for a in scan.attempts
        )
        return scan.model_copy(update={"attempts": attempts})

    def log(self, action, data, conn=None):
        if conn is None:
            with self.engine.begin() as db:
                return self.log(action, data, db)
        conn.execute(
            events.insert().values(
                time=datetime.now(UTC).isoformat(),
                role=actor.get(),
                action=action,
                body=self.encode(json.dumps(data)),
            )
        )

    def history(self, action=None, limit=100):
        q = select(events).order_by(events.c.id.desc()).limit(limit)
        if action:
            q = q.where(events.c.action == action)
        with self.engine.connect() as db:
            return [
                {
                    "id": r.id,
                    "time": r.time,
                    "role": r.role,
                    "action": r.action,
                    "data": json.loads(self.decode(r.body)),
                }
                for r in db.execute(q)
            ]

    def log_unique(self, action, identifier, data):
        digest = sha256(f"{action}/{identifier}".encode()).hexdigest()
        with self.engine.begin() as db:
            db.execute(reservations.insert().values(digest=digest))
            self.log(action, data, db)

    @contextmanager
    def trial(self, finding, timeout):
        """Claim before invoking a callback. Never keep a transaction across an await."""
        owner = uuid4().hex
        now = int(time())
        try:
            with self.engine.begin() as db:
                db.execute(
                    leases.delete().where(
                        leases.c.finding == finding, leases.c.expires < now
                    )
                )
                db.execute(
                    leases.insert().values(
                        finding=finding, owner=owner, expires=now + int(timeout) + 60
                    )
                )
                if db.scalar(
                    select(transitions.c.step).where(
                        transitions.c.finding == finding, transitions.c.step == "result"
                    )
                ):
                    raise TrialBusy
        except IntegrityError as exc:
            raise TrialBusy from exc
        try:
            yield
        finally:
            with self.engine.begin() as db:
                db.execute(
                    leases.delete().where(
                        leases.c.finding == finding, leases.c.owner == owner
                    )
                )

    def transition(self, step, data, scan=None):
        with self.engine.begin() as db:
            db.execute(transitions.insert().values(finding=data["finding"], step=step))
            if scan:
                self.save(scan, db)
                self.log("experiment.compared", data["comparison"], db)
            self.log("intelligence." + step, data, db)

    def save(self, scan, conn=None):
        if conn is not None:
            conn.execute(
                scans.insert().values(
                    id=scan.id, body=self.encode(scan.model_dump_json())
                )
            )
            self.log("scan.completed", {"scan": scan.id, "origin": scan.origin}, conn)
            return scan
        with self.engine.begin() as db:
            return self.save(scan, db)

    def get(self, scan_id):
        with self.engine.connect() as db:
            body = db.scalar(select(scans.c.body).where(scans.c.id == scan_id))
        return self.read_scan(body) if body else None

    def recent(self):
        ids = [e["data"]["scan"] for e in self.history("scan.completed", 50)]
        with self.engine.connect() as db:
            rows = dict(
                db.execute(
                    select(scans.c.id, scans.c.body).where(scans.c.id.in_(ids))
                ).all()
            )
            return [self.read_scan(rows[key]) for key in ids if key in rows]
