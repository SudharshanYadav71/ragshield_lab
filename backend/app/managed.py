"""TLS entry point for the standalone service on a private loopback port."""

import os
from pathlib import Path
from urllib.parse import urlsplit

import uvicorn


def settings(env):
    if env.get("RAGSHIELD_PRODUCTION") != "1":
        raise RuntimeError("Managed startup requires production mode")
    for name, schemes in (
        ("RAGSHIELD_DB", {"postgresql+psycopg"}),
        ("RAGSHIELD_REDIS_URL", {"redis", "rediss"}),
    ):
        parsed = urlsplit(env.get(name, ""))
        if parsed.scheme not in schemes or not parsed.hostname or not parsed.password:
            raise RuntimeError(f"Configure a credentialed service in {name}")
    port = int(env.get("RAGSHIELD_HTTPS_PORT", "8443"))
    if not 1 <= port <= 65535:
        raise RuntimeError("Choose an HTTPS port between 1 and 65535")
    cert = Path(env.get("RAGSHIELD_TLS_CERT", ""))
    key = Path(env.get("RAGSHIELD_TLS_KEY", ""))
    if not cert.is_file() or not key.is_file() or cert.samefile(key):
        raise RuntimeError("Configure separate TLS certificate and key files")
    return {
        "host": "127.0.0.1",
        "port": port,
        "proxy_headers": False,
        "access_log": False,
        "server_header": False,
        "ssl_certfile": str(cert),
        "ssl_keyfile": str(key),
    }


if __name__ == "__main__":
    options = settings(os.environ)
    from .main import create_app

    uvicorn.run(create_app(), **options)
