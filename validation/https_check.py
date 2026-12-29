"""Check a real TLS listener using disposable credentials and a private test certificate."""

import os
import ssl
import subprocess
import sys
import time
from datetime import UTC, datetime, timedelta
from ipaddress import ip_address

import httpx
from cryptography import x509
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import ec
from cryptography.x509.oid import NameOID


def certificate(root):
    # Both files live only in the infrastructure check's temporary directory.
    key = ec.generate_private_key(ec.SECP256R1())
    name = x509.Name([x509.NameAttribute(NameOID.COMMON_NAME, "localhost")])
    now = datetime.now(UTC)
    cert = (
        x509.CertificateBuilder()
        .subject_name(name)
        .issuer_name(name)
        .public_key(key.public_key())
        .serial_number(x509.random_serial_number())
        .not_valid_before(now - timedelta(minutes=1))
        .not_valid_after(now + timedelta(hours=1))
        .add_extension(
            x509.SubjectAlternativeName([x509.IPAddress(ip_address("127.0.0.1"))]),
            critical=False,
        )
        .sign(key, hashes.SHA256())
    )
    public, private = root / "local.pem", root / "local.key"
    public.write_bytes(cert.public_bytes(serialization.Encoding.PEM))
    with private.open("xb") as out:
        private.chmod(0o600)
        out.write(
            key.private_bytes(
                serialization.Encoding.PEM,
                serialization.PrivateFormat.PKCS8,
                serialization.NoEncryption(),
            )
        )
    return public, private


def check(root, port, scan, token):
    cert, key = certificate(root)
    env = {
        **os.environ,
        "RAGSHIELD_TLS_CERT": str(cert),
        "RAGSHIELD_TLS_KEY": str(key),
        "RAGSHIELD_HTTPS_PORT": str(port),
        "RAGSHIELD_REQUESTS_PER_MINUTE": "100",
    }
    context = ssl.create_default_context(cafile=str(cert))
    url = f"https://127.0.0.1:{port}/api/v1/"
    subprocess.run(
        [sys.executable, "-m", "backend.app.managed", "--check"],
        env=env,
        check=True,
        timeout=30,
        stdout=subprocess.DEVNULL,
    )
    for _ in range(2):
        with subprocess.Popen(
            [sys.executable, "-m", "backend.app.managed"],
            env=env,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        ) as service:
            try:
                with httpx.Client(
                    base_url=url, verify=context, trust_env=False, timeout=5
                ) as client:
                    end = time.monotonic() + 30
                    while service.poll() is None and time.monotonic() < end:
                        try:
                            response = client.get(
                                "dashboard",
                                headers={"Authorization": "Bearer " + token},
                            )
                            break
                        except httpx.ConnectError:
                            time.sleep(0.15)
                    else:
                        raise RuntimeError(
                            "The managed HTTPS service did not become ready"
                        )
                    response.raise_for_status()
                    for endpoint, expected in (("livez", "live"), ("readyz", "ready")):
                        probe = client.get(f"https://127.0.0.1:{port}/{endpoint}")
                        assert probe.status_code == 200 and probe.json() == {
                            "status": expected
                        }
                        assert "no-store" in probe.headers["cache-control"]
                    assert response.json()["simulation_enabled"] is False
                    assert "no-store" in response.headers["cache-control"]
                    report = client.get(
                        "reports/" + scan["id"],
                        headers={"Authorization": "Bearer " + token},
                    )
                    assert report.status_code == 200 and report.json() == scan
                    metrics = client.get(f"https://127.0.0.1:{port}/metrics")
                    metrics.raise_for_status()
                    assert "no-store" in metrics.headers["cache-control"]
                    assert "ragshield_requests_total 2" in metrics.text.splitlines()
                    assert (
                        "ragshield_request_duration_seconds_count 2"
                        in metrics.text.splitlines()
                    )
                    assert all(
                        value not in metrics.text
                        for value in (token, scan["id"], "/api/")
                    )
                    result = subprocess.run(
                        [
                            sys.executable,
                            "-m",
                            "backend.app.service_check",
                            "--port",
                            str(port),
                            "--ca",
                            str(cert),
                        ],
                        capture_output=True,
                        text=True,
                        timeout=15,
                        check=True,
                    )
                    assert (
                        result.stdout.strip()
                        == "Ready | 2 requests, 0 server errors, 0 rate limited"
                    )
            finally:
                if service.poll() is None:
                    service.terminate()
    return {
        "configuration_checked": True,
        "verified_https_starts": 2,
        "live_and_ready_after_each_start": True,
        "metrics_after_each_start": True,
        "supervisor_check_after_each_start": True,
        "same_report_after_restart": True,
        "public_listener": False,
    }
