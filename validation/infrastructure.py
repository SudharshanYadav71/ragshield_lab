"""Run with python -m validation.infrastructure against disposable local binaries."""

import json
import os
import secrets
import socket
import subprocess
import tempfile
import time
from contextlib import contextmanager
from pathlib import Path

import psycopg
import redis
from cryptography.fernet import Fernet
from fastapi.testclient import TestClient

from backend.app.main import create_app


def port():
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        return sock.getsockname()[1]


@contextmanager
def sandbox(root, pg, rdb):
    password = secrets.token_hex(24)
    password_file = root / "pgpass"
    password_file.write_text(password + "\n")
    pgport = port()
    db = root / "data"
    subprocess.run(
        [
            pg / "initdb",
            "-U",
            "lab",
            "--auth=scram-sha-256",
            "--pwfile",
            password_file,
            "-D",
            db,
            "--locale=C",
            "--encoding=UTF8",
        ],
        check=True,
        stdout=subprocess.DEVNULL,
        timeout=60,
    )
    ctl = [pg / "pg_ctl", "-D", db, "-w"]
    subprocess.run(
        [*ctl, "-l", root / "postgres.log", "-o", f"-h 127.0.0.1 -p {pgport}", "start"],
        check=True,
        timeout=70,
    )
    try:
        rp = port()
        key = secrets.token_hex(24)
        config = root / "test.conf"
        config.write_text(
            f'bind 127.0.0.1\nport {rp}\nrequirepass {key}\nsave ""\nappendonly no\n'
        )
        with subprocess.Popen(
            [rdb, config.name], cwd=root, stdout=subprocess.DEVNULL
        ) as child:
            try:
                with redis.Redis(
                    host="127.0.0.1", port=rp, password=key, socket_timeout=1
                ) as conn:
                    for _ in range(100):
                        if child.poll() is not None:
                            raise RuntimeError("Redis startup failed")
                        try:
                            if conn.ping():
                                break
                        except redis.ConnectionError:
                            time.sleep(0.1)
                    else:
                        raise RuntimeError("Redis not ready")
                    os.environ.update(
                        RAGSHIELD_DB=f"postgresql+psycopg://lab:{password}@127.0.0.1:{pgport}/postgres",
                        RAGSHIELD_REDIS_URL=f"redis://:{key}@127.0.0.1:{rp}/0",
                    )
                    yield conn
            finally:
                if child.poll() is None:
                    child.terminate()
    finally:
        subprocess.run([*ctl, "-m", "fast", "stop"], check=True, timeout=70)


def verify(conn):
    token = secrets.token_hex(32)
    os.environ.update(
        RAGSHIELD_TENANT="sandbox",
        RAGSHIELD_TOKEN=token,
        RAGSHIELD_PRODUCTION="1",
        RAGSHIELD_SIGNING_KEY=secrets.token_hex(32),
        RAGSHIELD_DATA_KEY=Fernet.generate_key().decode(),
        RAGSHIELD_REQUESTS_PER_MINUTE="2",
    )

    def client():
        return TestClient(
            create_app(),
            base_url="https://testserver/api/v1/",
            headers={"Authorization": "Bearer " + token},
        )

    with client() as a, client() as b:
        assert a.get("http://testserver/api/v1/dashboard").status_code == 403
        r = a.post("redteam/regression", json={})
        r.raise_for_status()
        scan = r.json()
        assert b.get("reports/" + scan["id"]).json() == scan
        assert a.get("dashboard").status_code == 429
        keys = list(conn.scan_iter("ragshield:rate:*"))
        assert len(keys) == 1 and 0 < conn.ttl(keys[0]) <= 60
        with psycopg.connect(os.environ["RAGSHIELD_DB"].replace("+psycopg", "")) as db:
            pg_version = db.execute("show server_version").fetchone()[0]
            enc = db.execute(
                "select body from scans where id=%s", (scan["id"],)
            ).fetchone()[0]
            assert "local-sdk" not in enc
            assert (
                db.execute(
                    "select count(*) from audit_logs where action='scan.completed'"
                ).fetchone()[0]
                == 1
            )
        return {
            "postgres": pg_version,
            "redis": conn.info("server")["redis_version"],
            "checks": [
                "HTTP rejected in production mode",
                "encrypted scan and audit write",
                "second app reads identical report",
                "shared rate limit returned 429",
                "counter expires within 60 seconds",
            ],
        }


if __name__ == "__main__":
    if not __debug__:
        raise RuntimeError("Run without Python optimization")
    pg = Path(
        os.getenv(
            "VALIDATION_PG_BIN",
            ".venv/lab/node_modules/@embedded-postgres/windows-x64/native/bin",
        )
    ).resolve()
    rdb = Path(
        os.getenv(
            "VALIDATION_REDIS_BIN",
            ".venv/redis/Redis-7.4.11-Windows-x64-cygwin/redis-server.exe",
        )
    ).resolve()
    for name in list(os.environ):
        if name.startswith("RAGSHIELD_"):
            del os.environ[name]
    with (
        tempfile.TemporaryDirectory() as folder,
        sandbox(Path(folder), pg, rdb) as conn,
    ):
        report = verify(conn)
    print(json.dumps(report, indent=2))
    Path("reports").mkdir(exist_ok=True)
    Path("reports/infrastructure.json").write_text(json.dumps(report, indent=2))
