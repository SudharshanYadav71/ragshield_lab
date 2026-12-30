"""Run with python -m validation.infrastructure against disposable local binaries."""

import argparse
import json
import os
import secrets
import socket
import subprocess
import tempfile
import time
from concurrent.futures import ThreadPoolExecutor
from contextlib import ExitStack, contextmanager
from datetime import UTC, datetime
from pathlib import Path

import psycopg
import redis
from cryptography.fernet import Fernet
from fastapi.testclient import TestClient

from backend.app.main import create_app
from backend.app.redteam.engine.scan_manager import ScanStore, schema
from validation.https_check import check as check_https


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


def recovery_drill(folder, scan):
    """Round-trip only the disposable fixture through a second, empty database."""
    url = os.environ["RAGSHIELD_DB"]
    if not url.startswith("postgresql+psycopg://lab:") or "@127.0.0.1:" not in url:
        raise RuntimeError("Expected the local validation cluster")
    source = url.replace("+psycopg", "", 1)
    target = url.rsplit("/", 1)[0] + "/recovery"
    counts = {}
    with psycopg.connect(source, autocommit=True) as db:
        if db.info.host != "127.0.0.1" or db.info.dbname != "postgres":
            raise RuntimeError("Expected the isolated loopback fixture")
        db.execute("CREATE DATABASE recovery")
        with db.transaction():
            db.execute("SET TRANSACTION ISOLATION LEVEL REPEATABLE READ, READ ONLY")
            for name in schema.tables:
                table = psycopg.sql.Identifier(name)
                counts[name] = db.execute(
                    psycopg.sql.SQL("SELECT count(*) FROM {}").format(table)
                ).fetchone()[0]
                statement = psycopg.sql.SQL("COPY {} TO STDOUT (FORMAT BINARY)").format(
                    table
                )
                with (
                    db.cursor().copy(statement) as stream,
                    (folder / name).open("xb") as output,
                ):
                    for chunk in stream:
                        output.write(chunk)

    restored = ScanStore(target)
    try:
        with psycopg.connect(target.replace("+psycopg", "", 1)) as db:
            for name, count in counts.items():
                table = psycopg.sql.Identifier(name)
                statement = psycopg.sql.SQL(
                    "COPY {} FROM STDIN (FORMAT BINARY)"
                ).format(table)
                with (
                    db.cursor().copy(statement) as stream,
                    (folder / name).open("rb") as data,
                ):
                    while chunk := data.read(65536):
                        stream.write(chunk)
                assert (
                    db.execute(
                        psycopg.sql.SQL("SELECT count(*) FROM {}").format(table)
                    ).fetchone()[0]
                    == count
                )
            db.execute(
                "SELECT setval(pg_get_serial_sequence('audit_logs','id'), max(id)) FROM audit_logs"
            )
        restored.check_storage()
        assert restored.get(scan["id"]).model_dump(mode="json") == scan
        prior = restored.history("scan.completed", 1)[0]
        assert prior["data"]["scan"] == scan["id"]
        restored.log("recovery.checked", {"restored": True})
        assert restored.history(limit=1)[0]["id"] > prior["id"]
    finally:
        restored.engine.dispose()
    return {"tables": len(counts), "same_report": True, "audit_read_and_append": True}


def verify(conn, folder):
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
            client=("127.0.0.1", 49999),
            headers={"Authorization": "Bearer " + token},
        )

    with client() as a, client() as b:
        assert a.get("https://testserver/livez").json() == {"status": "live"}
        assert a.get("https://testserver/readyz").json() == {"status": "ready"}
        assert not list(conn.scan_iter("ragshield:rate:*"))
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
    # The only key belongs to the disposable instance created above.
    conn.delete(keys[0])
    os.environ["RAGSHIELD_REQUESTS_PER_MINUTE"] = "24"
    with ExitStack() as stack:
        workers = [stack.enter_context(client()) for _ in range(4)]

        def read_report(i):
            response = workers[i % len(workers)].get("reports/" + scan["id"])
            if response.status_code == 200:
                assert response.json() == scan
            return response.status_code

        with ThreadPoolExecutor(max_workers=8) as pool:
            codes = list(pool.map(read_report, range(32)))
        assert codes.count(200) == 24 and codes.count(429) == 8
        assert int(conn.get(keys[0])) == 32 and 0 < conn.ttl(keys[0]) <= 60
    # Bind without listening so no other process can take the test port.
    with socket.socket() as offline:
        offline.bind(("127.0.0.1", 0))
        original = os.environ["RAGSHIELD_REDIS_URL"]
        try:
            os.environ["RAGSHIELD_REDIS_URL"] = (
                f"redis://127.0.0.1:{offline.getsockname()[1]}/0"
            )
            with client() as unavailable:
                assert unavailable.get("https://testserver/livez").status_code == 200
                probe = unavailable.get("https://testserver/readyz")
                assert probe.status_code == 503 and probe.json() == {
                    "status": "unavailable"
                }
                assert unavailable.get("reports/" + scan["id"]).status_code == 503
        finally:
            os.environ["RAGSHIELD_REDIS_URL"] = original
    recovery = recovery_drill(folder, scan)
    tls = check_https(folder, port(), scan, token)
    return {
        "observed": datetime.now(UTC).isoformat(),
        "scope": "Isolated loopback PostgreSQL and Redis, application clients and HTTPS service restarts",
        "transport": tls,
        "restored_fixture": recovery,
        "concurrency": {
            "apps": len(workers),
            "requests": len(codes),
            "read": codes.count(200),
            "limited": codes.count(429),
        },
        "postgres": pg_version,
        "redis": conn.info("server")["redis_version"],
        "checks": [
            "HTTP rejected in production mode",
            "encrypted scan and audit write",
            "second app reads identical report",
            "shared rate limit returned 429",
            "counter expires within 60 seconds",
            "reopened apps share one concurrent request budget",
            "Redis outage returned 503",
            "Redis outage left liveness at 200 and readiness at 503",
            "Probes did not consume request budgets",
        ],
    }


if __name__ == "__main__":
    if not __debug__:
        raise RuntimeError("Run without Python optimization")
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--output",
        type=Path,
        help="Use a fresh report path and preserve earlier evidence",
    )
    args = parser.parse_args()
    if args.output and args.output.exists():
        parser.error("Choose an unused report path")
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
        report = verify(conn, Path(folder))
    print(json.dumps(report, indent=2))
    dest = args.output or Path("reports/infrastructure.json")
    dest.parent.mkdir(exist_ok=True, parents=True)
    with dest.open("x" if args.output else "w", encoding="utf8") as out:
        json.dump(report, out, indent=2)
        out.write("\n")
