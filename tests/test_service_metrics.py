import secrets

import httpx
import pytest
from fastapi.testclient import TestClient

from backend.app.core.operations import Operations
from backend.app.main import create_app
from backend.app.service_check import check


@pytest.mark.parametrize(
    "requests,errors,limited,ready,code",
    [
        (19, 1, 0, True, 0),
        (20, 1, 0, True, 1),
        (20, 0, 4, True, 1),
        (20, 0, 3, True, 0),
        (20, 0, 0, False, 2),
        (20, 5, 16, True, 3),
        ("unknown", 0, 0, True, 3),
    ],
)
def test_supervisor_health_and_window_thresholds(
    requests, errors, limited, ready, code
):
    def handle(req):
        if req.url.path == "/livez":
            return httpx.Response(200, json={"status": "live"})
        if req.url.path == "/readyz":
            return httpx.Response(200 if ready else 503, json={"status": "ready"})
        assert req.url.path == "/metrics"
        return httpx.Response(
            200,
            text=(
                f"ragshield_window_requests {requests}\n"
                f"ragshield_window_errors {errors}\n"
                f"ragshield_window_limited {limited}\n"
            ),
        )

    with httpx.Client(
        transport=httpx.MockTransport(handle), base_url="https://127.0.0.1"
    ) as client:
        assert check(client)[0] == code


def test_bounded_recent_window_and_persistent_counters():
    now = [0.0]
    stats = Operations(lambda: now[0])
    assert stats.snapshot()["p95_upper_ms"] is None
    for _ in range(18):
        stats.record(200, 0.025)
    stats.record(429, 0.05)
    stats.record(503, 62)
    snap = stats.snapshot()
    assert snap["p95_upper_ms"] == 50
    assert snap["errors"] == snap["limited"] == 1
    assert sum(snap["series"]) == 20 and len(snap["series"]) == 30
    stats.record(500, 64)
    assert stats.snapshot()["overflow"]
    now[0] = 300.0
    assert stats.snapshot()["requests"] == 0
    for i in range(100):
        now[0] += 10
        stats.record(200, 0.02)
    assert len(stats.window) == stats.snapshot()["requests"] == 30
    exported = stats.exposition()
    assert 'ragshield_request_duration_seconds_bucket{le="0.025"} 118' in exported
    assert 'ragshield_request_duration_seconds_bucket{le="+Inf"} 121' in exported
    assert "ragshield_server_errors_total 2" in exported


def test_activity_only_admin_without_self_counting_or_request_data(
    monkeypatch, tmp_path
):
    admin, viewer = secrets.token_urlsafe(), secrets.token_urlsafe()
    monkeypatch.setenv("RAGSHIELD_TOKEN", admin)
    monkeypatch.setenv("RAGSHIELD_VIEWER_TOKEN", viewer)
    monkeypatch.setenv("RAGSHIELD_DB", str(tmp_path / "counters.db"))
    with TestClient(create_app(), base_url="https://testserver") as client:
        route = "/api/v1/operations"
        assert client.get(route).status_code == 401
        assert (
            client.get(route, headers={"Authorization": "Bearer " + viewer}).status_code
            == 403
        )
        headers = {"Authorization": "Bearer " + admin}
        assert client.get(route, headers=headers).json()["requests"] == 0
        assert (
            client.get(
                "/api/v1/dashboard?name=synthetic-case", headers=headers
            ).status_code
            == 200
        )
        response = client.get(route, headers=headers)
        assert response.json()["requests"] == 1 and response.json()["active"] == 0
        assert "no-store" in response.headers["cache-control"]
        assert all(
            x not in response.text
            for x in ("synthetic-case", "dashboard", admin, viewer)
        )
