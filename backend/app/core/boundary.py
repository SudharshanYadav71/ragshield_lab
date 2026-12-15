import logging
import os
from collections import OrderedDict
from hashlib import sha256
from time import monotonic

from fastapi.responses import JSONResponse
from redis.asyncio import Redis
from redis.exceptions import RedisError

log = logging.getLogger("ragshield.security")


class Boundary:
    """Bound buffered JSON requests and per-client work in each worker."""

    def __init__(self, app, *, local_only=False):
        self.app = app
        self.local_only = local_only
        self.clients = OrderedDict()
        self.limit = int(os.getenv("RAGSHIELD_REQUESTS_PER_MINUTE", "300"))
        self.production = os.getenv("RAGSHIELD_PRODUCTION") == "1"
        self.redis_url = os.getenv("RAGSHIELD_REDIS_URL")
        self.redis = None
        self.namespace = os.getenv("RAGSHIELD_TENANT", "default")

    async def over_limit(self, client):
        if self.redis_url:
            if self.redis is None:
                self.redis = Redis.from_url(
                    self.redis_url, socket_connect_timeout=2, socket_timeout=2
                )
            digest = sha256(f"{self.namespace}/{client}".encode()).hexdigest()
            key = "ragshield:rate:" + digest
            async with self.redis.pipeline(transaction=True) as pipe:
                pipe.incr(key)
                pipe.expire(key, 60, nx=True)
                count, _ = await pipe.execute()
            return count > self.limit
        now = monotonic()
        start, n = self.clients.pop(client, (now, 0))
        if now - start >= 60:
            start, n = now, 0
        self.clients[client] = (start, n + 1)
        if len(self.clients) > 4096:
            self.clients.popitem(last=False)
        return n >= self.limit

    async def __call__(self, scope, receive, send):
        if scope["type"] == "lifespan":
            try:
                return await self.app(scope, receive, send)
            finally:
                if self.redis is not None:
                    await self.redis.aclose()
                    self.redis = None
        if scope["type"] != "http":
            return await self.app(scope, receive, send)

        async def secure(message):
            if message["type"] == "http.response.start":
                if message["status"] in {401, 403, 413, 429, 503}:
                    # Never include supplied paths, headers, bodies or query strings.
                    route = getattr(scope.get("route"), "path", "unmatched")
                    log.warning(
                        "request_denied status=%s route=%s", message["status"], route
                    )
                message["headers"].extend(
                    [
                        (b"x-content-type-options", b"nosniff"),
                        (b"cache-control", b"no-store"),
                        (b"referrer-policy", b"no-referrer"),
                        (
                            b"content-security-policy",
                            b"default-src 'self'; style-src 'self' 'unsafe-inline'; base-uri 'none'; frame-ancestors 'none'; object-src 'none'; form-action 'self'",
                        ),
                    ]
                )
            await send(message)

        async def reject(code):
            await JSONResponse({"detail": "Request rejected"}, status_code=code)(
                scope, receive, secure
            )

        if self.production and scope["scheme"] != "https":
            return await reject(403)
        client = (scope.get("client") or ("unknown",))[0]
        if self.local_only and client not in {"127.0.0.1", "::1", "testclient"}:
            return await reject(403)
        if not scope["path"].startswith("/api/"):
            return await self.app(scope, receive, secure)
        try:
            limited = await self.over_limit(client)
        except RedisError:
            return await reject(503)
        if limited:
            return await reject(429)
        body = bytearray()
        while True:
            message = await receive()
            if message["type"] == "http.disconnect":
                return
            body.extend(message.get("body", b""))
            if len(body) > 4 * 1024 * 1024:
                return await reject(413)
            if not message.get("more_body"):
                break
        sent = False

        async def buffered():
            nonlocal sent
            if sent:
                return await receive()
            sent = True
            return {"type": "http.request", "body": bytes(body), "more_body": False}

        return await self.app(scope, buffered, secure)
