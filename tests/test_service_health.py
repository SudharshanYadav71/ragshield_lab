import asyncio
import os
import secrets

import pytest
from cryptography.fernet import Fernet
from fastapi.testclient import TestClient

from backend.app.core import health
from backend.app.main import create_app
from backend.app.managed import settings
from backend.app.redteam.engine.scan_manager import ScanStore


@pytest.fixture
def environment(monkeypatch, tmp_path):
    for name in list(os.environ):
        if name.startswith("RAGSHIELD_"):
            monkeypatch.delenv(name)
    db = str(tmp_path / "ops.db")
    for name, value in {
        "PRODUCTION": "1",
        "TENANT": "lab",
        "TOKEN": secrets.token_urlsafe(),
        "SIGNING_KEY": secrets.token_urlsafe(),
        "DATA_KEY": Fernet.generate_key().decode(),
        "DB": db,
    }.items():
        monkeypatch.setenv("RAGSHIELD_" + name, value)
    return db


def test_health_requires_production_https_and_local_client(environment, monkeypatch):
    for ip, base, expected in [
        ("127.0.0.1", "https://testserver", 200),
        ("127.0.0.1", "http://testserver", 403),
        ("192.0.2.1", "https://testserver", 404),
    ]:
        with TestClient(create_app(), base_url=base, client=(ip, 44001)) as client:
            assert client.get("/livez").status_code == expected
            metrics = client.get("/metrics")
            assert metrics.status_code == expected
            if expected == 200:
                assert "ragshield_requests_total 0" in metrics.text
                assert "no-store" in metrics.headers["cache-control"]
            ready = client.get("/readyz")
            assert ready.status_code == (503 if expected == 200 else expected)
            assert "no-store" in ready.headers["cache-control"]
            if expected == 200:
                assert ready.json() == {"status": "unavailable"}
                assert client.post("/readyz").status_code == 405
    monkeypatch.delenv("RAGSHIELD_PRODUCTION")
    with TestClient(create_app()) as demo:
        assert demo.get("/readyz").status_code == 404
        assert demo.get("/metrics").status_code == 404


def test_old_encrypted_records_require_the_matching_key(environment, monkeypatch):
    store = ScanStore(environment)
    store.log("test", {"name": "synthetic"})
    store.engine.dispose()
    with monkeypatch.context() as patch:
        patch.setenv("RAGSHIELD_DATA_KEY", Fernet.generate_key().decode())
        with pytest.raises(RuntimeError, match="Cannot read encrypted"):
            ScanStore(environment)
    restored = ScanStore(environment)
    assert restored.history("test")[0]["data"] == {"name": "synthetic"}
    restored.engine.dispose()


def test_probe_coalesces_calls_and_recovers_after_failure():
    calls = []

    async def check():
        calls.append(1)
        if len(calls) == 1:
            raise OSError("sensitive service message")
        return True

    async def scenario():
        probe = health.Readiness(None, None)
        probe.dependencies = check
        assert not any(await asyncio.gather(*(probe.ready() for _ in range(16))))
        assert not await probe.ready() and len(calls) == 1
        probe.expires = 0
        assert await probe.ready() and len(calls) == 2

    asyncio.run(scenario())


def test_slow_probe_fails_closed_and_is_not_duplicated(monkeypatch):
    monkeypatch.setattr(health, "PROBE_TIMEOUT", 0.01)

    async def scenario():
        probe = health.Readiness(None, None)
        resume = asyncio.Event()
        probe.dependencies = resume.wait
        assert not await probe.ready()
        original = probe.pending
        assert not await probe.ready()
        assert probe.pending is original
        resume.set()
        assert not await original

    asyncio.run(scenario())


def test_expired_probe_cannot_cache_success_on_coarse_clock(monkeypatch):
    monkeypatch.setattr(health, "PROBE_TIMEOUT", 0.01)
    monkeypatch.setattr(health, "monotonic", lambda: 1.0)

    async def scenario():
        probe = health.Readiness(None, None)
        resume = asyncio.Event()
        probe.dependencies = resume.wait
        assert not await probe.ready()
        resume.set()
        assert not await probe.pending
        assert not await probe.ready()
        # The healthy follow-up uses the normal deadline. On Windows the
        # forced 10 ms test timeout can precede even a ready task.
        monkeypatch.setattr(health, "PROBE_TIMEOUT", 3.0)
        probe.expires = 0
        assert await probe.ready()

    asyncio.run(scenario())


def test_managed_remote_services_require_verified_transport(tmp_path):
    cert = tmp_path / "cert"
    key = tmp_path / "key"
    cert.touch()
    key.touch()
    pg = "postgresql+psycopg://test:fixture@pg.example.invalid/workspace"
    redis = "rediss://:fixture@cache.example.invalid:6380/0"
    env = {
        "RAGSHIELD_PRODUCTION": "1",
        "RAGSHIELD_DB": pg + "?sslmode=verify-full",
        "RAGSHIELD_REDIS_URL": redis,
        "RAGSHIELD_TLS_CERT": str(cert),
        "RAGSHIELD_TLS_KEY": str(key),
    }
    assert settings(env)["host"] == "127.0.0.1"
    for name, invalid in [
        ("DB", pg),
        ("DB", pg + "?sslmode=require"),
        ("DB", pg + "?sslmode=verify-full&sslmode=disable"),
        (
            "DB",
            pg.replace("pg.example.invalid", "localhost")
            + "?host=other.example.invalid",
        ),
        ("REDIS_URL", redis.replace("rediss:", "redis:")),
        ("REDIS_URL", redis + "?ssl_check_hostname=false"),
        ("REDIS_URL", redis + "?ssl_cert_reqs=none"),
    ]:
        with pytest.raises(RuntimeError) as error:
            settings({**env, "RAGSHIELD_" + name: invalid})
        assert "fixture" not in str(error.value)
