import hmac
import secrets
import time
from urllib.parse import urlsplit

import httpx


def signature(key, timestamp, nonce, path, body):
    payload = b"\n".join([b"POST", timestamp.encode(), nonce.encode(), path, body])
    return hmac.digest(key.encode(), payload, "sha256").hex()


class Client:
    def __init__(self, base_url, token, timeout=5, *, signing_key=None):
        self.signing_key = signing_key
        parsed = urlsplit(base_url)
        if (
            not parsed.hostname
            or parsed.username
            or parsed.password
            or parsed.query
            or parsed.fragment
            or (
                parsed.scheme != "https"
                and not (
                    parsed.scheme == "http"
                    and parsed.hostname in ("localhost", "127.0.0.1", "::1")
                )
            )
        ):
            raise ValueError("Use an HTTPS service URL or local loopback")
        self.base_url = base_url.rstrip("/") + "/api/v1/defence/"
        self.headers = {"Authorization": f"Bearer {token}"}
        self.timeout = timeout

    def check(self, operation, request, trace_id=None):
        if operation not in (
            "inspect-retrieved",
            "build-context",
            "inspect-response",
            "validate-tool",
        ):
            raise ValueError("Unknown defence hook")
        outgoing = httpx.Request(
            "POST",
            self.base_url + operation,
            headers=self.headers,
            params={"trace_id": trace_id} if trace_id else {},
            json=request.model_dump(mode="json"),
        )
        if self.signing_key:
            stamp = str(int(time.time()))
            nonce = secrets.token_hex(16)
            outgoing.headers.update(
                {
                    "X-Rag-Time": stamp,
                    "X-Rag-Nonce": nonce,
                    "X-Rag-Signature": signature(
                        self.signing_key,
                        stamp,
                        nonce,
                        outgoing.url.raw_path,
                        outgoing.content,
                    ),
                }
            )
        with httpx.Client(timeout=self.timeout, follow_redirects=False) as client:
            response = client.send(outgoing)
        response.raise_for_status()
        return response.json()
