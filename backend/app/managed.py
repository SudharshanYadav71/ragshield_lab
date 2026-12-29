"""TLS entry point for the standalone service on a private loopback port."""

import argparse
import os
import ssl
from datetime import UTC, datetime
from pathlib import Path
from urllib.parse import parse_qs, urlsplit

import uvicorn
from cryptography import x509
from cryptography.fernet import Fernet
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric import rsa


def check_transport(name, url):
    """Keep local fixtures usable and require verified TLS for remote data services."""
    query = parse_qs(url.query, keep_blank_values=True)
    if any(k.lower() in {"host", "hostaddr", "port", "service"} for k in query):
        raise RuntimeError(
            f"Specify a single service address in the authority of {name}"
        )
    if url.hostname in {"localhost", "127.0.0.1", "::1"}:
        return
    if name == "RAGSHIELD_DB":
        if query.get("sslmode") != ["verify-full"]:
            raise RuntimeError("Remote PostgreSQL requires sslmode=verify-full")
    elif (
        url.scheme != "rediss"
        or query.get("ssl_cert_reqs", ["required"]) != ["required"]
        or query.get("ssl_check_hostname", ["true"]) not in (["true"], ["True"], ["1"])
    ):
        raise RuntimeError(
            "Remote Redis requires rediss with certificate and hostname verification"
        )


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
        check_transport(name, parsed)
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


def preflight():
    """Validate the startup environment before opening a listener or a database."""
    from .core.auth import authorization

    env = os.environ
    try:
        options = settings(env)
        if int(env.get("RAGSHIELD_REQUESTS_PER_MINUTE", "300")) < 1:
            raise ValueError
        for field in ("RAGSHIELD_DB", "RAGSHIELD_REDIS_URL"):
            url = urlsplit(env[field])
            if url.port == 0:
                raise ValueError
    except (ValueError, OSError):
        raise RuntimeError("Check service URLs, ports and request limit") from None
    token = env.get("RAGSHIELD_TOKEN")
    public = env.get("RAGSHIELD_JWT_PUBLIC_KEY_FILE")
    if not token and not public:
        raise RuntimeError("Configure an administrator token or JWT verification")
    try:
        Fernet(env.get("RAGSHIELD_DATA_KEY", "").encode("ascii"))
    except (ValueError, TypeError):
        raise RuntimeError("Configure a valid RAGSHIELD_DATA_KEY") from None
    try:
        if public and not isinstance(
            serialization.load_pem_public_key(Path(public).read_bytes()),
            rsa.RSAPublicKey,
        ):
            raise ValueError
        # Reuse the application's role, tenant and signing-key validation.
        # The returned request handler is never invoked in this offline check.
        authorization(token, None)
    except (ValueError, OSError):
        raise RuntimeError("Check the JWT verification key") from None
    try:
        leaf = x509.load_pem_x509_certificate(
            Path(options["ssl_certfile"]).read_bytes()
        )
        if (
            not leaf.not_valid_before_utc
            <= datetime.now(UTC)
            < leaf.not_valid_after_utc
        ):
            raise RuntimeError(
                "The configured certificate is outside its validity period"
            )
        ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER).load_cert_chain(
            options["ssl_certfile"], options["ssl_keyfile"], password=b""
        )
    except (ValueError, OSError):
        raise RuntimeError(
            "Check the TLS certificate and matching private key"
        ) from None
    return options


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--check", action="store_true", help="Check local configuration and exit"
    )
    args = parser.parse_args()
    try:
        options = preflight()
    except RuntimeError as exc:
        parser.error(str(exc))
    if args.check:
        print(
            "Local configuration checks passed. Service connectivity and certificate trust were not tested."
        )
        return
    from .main import create_app

    uvicorn.run(create_app(), **options)


if __name__ == "__main__":
    main()
