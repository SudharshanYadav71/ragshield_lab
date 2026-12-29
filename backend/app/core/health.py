"""Loopback-only service probes for the managed HTTPS listener."""

import asyncio
import os
from time import monotonic

from cryptography.fernet import InvalidToken
from fastapi import HTTPException, Request
from fastapi.responses import JSONResponse, PlainTextResponse
from redis.asyncio import Redis
from redis.exceptions import RedisError
from sqlalchemy.exc import SQLAlchemyError

PROBE_TIMEOUT = 3.0


class Readiness:
    """Share concurrent probes and keep a stalled driver from queuing more work."""

    def __init__(self, storage, redis_url):
        self.storage = storage
        self.redis_url = redis_url
        self.pending = None
        self.timed_out = False
        self.expires = 0.0
        self.last = False

    async def dependencies(self):
        if not self.redis_url:
            return False
        await asyncio.to_thread(self.storage)
        async with Redis.from_url(
            self.redis_url, socket_connect_timeout=1, socket_timeout=1
        ) as client:
            return await client.ping() is True

    async def probe(self):
        started = monotonic()
        try:
            self.last = (
                await self.dependencies()
                and not self.timed_out
                and monotonic() - started < PROBE_TIMEOUT
            )
        except (
            SQLAlchemyError,
            RedisError,
            OSError,
            InvalidToken,
            RuntimeError,
            ValueError,
        ):
            # Do not return exception strings, credentials or infrastructure details.
            self.last = False
        self.expires = monotonic() + 1
        return self.last

    async def ready(self):
        if monotonic() < self.expires:
            return self.last
        if not self.pending or self.pending.done():
            self.timed_out = False
            self.pending = asyncio.create_task(self.probe())
        if self.timed_out:
            return False
        pending = self.pending
        try:
            async with asyncio.timeout(PROBE_TIMEOUT):
                return await asyncio.shield(pending)
        except TimeoutError:
            # On a coarse clock the scheduler can time out a waiter before the
            # elapsed clock advances. A late completion must never cache success.
            if self.pending is pending:
                self.timed_out = True
                self.last = False
            return False


def install(app, storage, operations):
    status = Readiness(storage, os.getenv("RAGSHIELD_REDIS_URL"))

    def require_local(request):
        if request.client is None or request.client.host not in {"127.0.0.1", "::1"}:
            raise HTTPException(404)

    @app.get("/metrics", include_in_schema=False)
    async def metrics(request: Request):
        require_local(request)
        return PlainTextResponse(
            operations.exposition(),
            media_type="text/plain; version=0.0.4; charset=utf-8",
        )

    @app.get("/livez", include_in_schema=False)
    async def live(request: Request):
        require_local(request)
        return {"status": "live"}

    @app.get("/readyz", include_in_schema=False)
    async def ready(request: Request):
        require_local(request)
        if await status.ready():
            return {"status": "ready"}
        return JSONResponse({"status": "unavailable"}, status_code=503)
