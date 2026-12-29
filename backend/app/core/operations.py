"""Bounded per-worker telemetry. No paths, bodies, subjects or client identifiers."""

from dataclasses import dataclass, field
from math import ceil
from time import monotonic

BUCKETS = (10, 25, 50, 100, 250, 500, 1000, 2000, 5000, 15000, 60000)
STEP = 10
WINDOW = 30


@dataclass
class Counts:
    requests: int = 0
    errors: int = 0
    limited: int = 0
    elapsed: float = 0.0
    bins: list[int] = field(default_factory=lambda: [0] * len(BUCKETS))

    def record(self, code, elapsed):
        self.requests += 1
        self.errors += int(code >= 500)
        self.limited += int(code == 429)
        self.elapsed += elapsed
        for i, bound in enumerate(BUCKETS):
            if elapsed * 1000 <= bound:
                self.bins[i] += 1


class Operations:
    def __init__(self, clock=monotonic):
        self.clock = clock
        self.total = Counts()
        self.active = 0
        self.window = {}

    def prune(self):
        tick = int(self.clock() // STEP)
        while self.window and next(iter(self.window)) <= tick - WINDOW:
            del self.window[next(iter(self.window))]
        return tick

    def record(self, status, elapsed):
        tick = self.prune()
        if tick not in self.window:
            self.window[tick] = Counts()
        self.window[tick].record(status, elapsed)
        self.total.record(status, elapsed)

    def snapshot(self):
        tick = self.prune()
        series = [
            self.window.get(i, Counts()) for i in range(tick - WINDOW + 1, tick + 1)
        ]
        count = sum(x.requests for x in series)
        errors = sum(x.errors for x in series)
        limited = sum(x.limited for x in series)
        upper = next(
            (
                ms
                for i, ms in enumerate(BUCKETS)
                if count and sum(x.bins[i] for x in series) >= ceil(count * 0.95)
            ),
            None,
        )
        return {
            "active": self.active,
            "requests": count,
            "errors": errors,
            "limited": limited,
            "p95_upper_ms": upper,
            "overflow": bool(count and upper is None),
            "step_seconds": STEP,
            "series": [x.requests for x in series],
        }

    def exposition(self):
        c = self.total
        recent = self.snapshot()
        lines = []
        for name, kind, value in (
            ("requests_total", "counter", c.requests),
            ("server_errors_total", "counter", c.errors),
            ("rate_limited_total", "counter", c.limited),
            ("in_flight", "gauge", self.active),
            ("window_requests", "gauge", recent["requests"]),
            ("window_errors", "gauge", recent["errors"]),
            ("window_limited", "gauge", recent["limited"]),
        ):
            lines.extend(
                [f"# TYPE ragshield_{name} {kind}", f"ragshield_{name} {value}"]
            )
        name = "ragshield_request_duration_seconds"
        lines.append(f"# TYPE {name} histogram")
        for ms, n in zip(BUCKETS, c.bins, strict=True):
            lines.append(f'{name}_bucket{{le="{ms / 1000:g}"}} {n}')
        lines.extend(
            [
                f'{name}_bucket{{le="+Inf"}} {c.requests}',
                f"{name}_count {c.requests}",
                f"{name}_sum {c.elapsed:.9f}",
            ]
        )
        return "\n".join(lines) + "\n"


class ObserveAPI:
    def __init__(self, app, stats):
        self.app = app
        self.stats = stats

    async def __call__(self, scope, receive, send):
        if (
            scope["type"] != "http"
            or not scope["path"].startswith("/api/v1/")
            or scope["path"] == "/api/v1/operations"
        ):
            return await self.app(scope, receive, send)
        code = 500
        started = self.stats.clock()
        self.stats.active += 1

        async def capture(message):
            nonlocal code
            if message["type"] == "http.response.start":
                code = message["status"]
            await send(message)

        try:
            return await self.app(scope, receive, capture)
        except BaseException:
            code = 500
            raise
        finally:
            self.stats.active -= 1
            self.stats.record(code, self.stats.clock() - started)
