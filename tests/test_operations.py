import asyncio
import os
import secrets

import pytest
from cryptography.fernet import Fernet
from fastapi import HTTPException
from ragshield import Policy
from sqlalchemy import update

from backend.app.core.key_store import assessment_key
from backend.app.jobs import AssessmentJobs, jobs
from backend.app.northstar import Northstar
from backend.app.redteam.engine.scan_manager import ScanStore


def test_mounted_key(tmp_path, monkeypatch):
    workspace = tmp_path / "workspace"
    workspace.mkdir()
    key = Fernet.generate_key()
    legacy = workspace / "data.key"
    legacy.write_bytes(key)
    monkeypatch.setenv("NORTHSTAR_DATA_KEY_FILE", str(legacy))
    with pytest.raises(RuntimeError):
        assessment_key(workspace)
    mounted = tmp_path / "mounted"
    monkeypatch.setenv("NORTHSTAR_DATA_KEY_FILE", str(mounted))
    mounted.write_bytes(Fernet.generate_key())
    with pytest.raises(RuntimeError):
        assessment_key(workspace)
    mounted.write_bytes(key)
    assert assessment_key(workspace) == key


@pytest.mark.skipif(os.name != "nt", reason="Windows user key store")
def test_migrate_legacy_key(tmp_path, monkeypatch):
    monkeypatch.delenv("NORTHSTAR_DATA_KEY_FILE", raising=False)
    monkeypatch.setenv("LOCALAPPDATA", str(tmp_path / "profile"))
    workspace = tmp_path / "workspace"
    workspace.mkdir()
    key = Fernet.generate_key()
    legacy = workspace / "data.key"
    legacy.write_bytes(key)
    (workspace / "assessments.db").touch()
    assert assessment_key(workspace) == key
    assert not legacy.exists()
    assert assessment_key(workspace) == key
    legacy.write_bytes(Fernet.generate_key())
    with pytest.raises(RuntimeError):
        assessment_key(workspace)
    assert legacy.exists()


@pytest.fixture
def stores(tmp_path, monkeypatch):
    monkeypatch.setenv("RAGSHIELD_DATA_KEY", Fernet.generate_key().decode())
    return [ScanStore(str(tmp_path / "checks.db")) for _ in range(2)]


def test_shared_grant_is_single_use(stores):
    a, b = Northstar(secrets.token_urlsafe()), Northstar(secrets.token_urlsafe())
    a.store, b.store = stores
    policy = Policy(version="trial-b")
    with a.grant(policy) as (scope, trace):
        with pytest.raises(HTTPException):
            b.scoped_policy(scope, trace, "inspect_response")
        assert b.scoped_policy(scope, trace, "build_context") == policy
        with pytest.raises(HTTPException):
            a.scoped_policy(scope, trace, "build_context")
        assert a.scoped_policy(scope, trace, "inspect_response") == policy
        with pytest.raises(HTTPException):
            b.scoped_policy(scope, trace, "inspect_response")
    with pytest.raises(HTTPException):
        b.scoped_policy(scope, trace, "build_context")


class Catalog:
    async def describe(self):
        return {"revision": "a" * 32}


def test_queue_recovers_once_and_rejects_stale_worker(stores):
    a, b = [
        AssessmentJobs(store, Catalog(), lambda: Policy(version="v1"))
        for store in stores
    ]
    asyncio.run(a.submit())
    with pytest.raises(HTTPException) as exc:
        asyncio.run(b.submit())
    assert exc.value.status_code == 409
    first = a.claim()
    assert b.claim() is None

    def expire():
        with a.store.engine.begin() as db:
            db.execute(update(jobs).values(expires=0))

    expire()
    second = b.claim()
    assert second["attempts"] == 1 and second["owner"] != first["owner"]
    b.progress(second, 4, 62)
    a.progress(first, 12, 62)
    assert b.latest()[0]["completed"] == 4
    a.finish(first, "Complete")
    assert b.latest()[0]["state"] == "Running"
    expire()
    assert asyncio.run(a.process())
    assert b.latest()[0]["state"] == "Interrupted"
    asyncio.run(b.submit())
    a.active = lambda: Policy(version="v2")
    assert asyncio.run(a.process())
    assert {item["state"] for item in b.latest()} == {"Interrupted", "Policy changed"}
