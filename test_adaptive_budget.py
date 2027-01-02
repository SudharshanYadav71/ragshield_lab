import app


def test_timing_requires_enough_verified_first_attempts():
    samples = [1000, 1300, 1600]
    assert app.first_window(22, samples) == 22
    assert app.first_window(22, samples + [1700]) == 11
    assert app.first_window(6, samples + [9000]) == 6
    assert app.first_window(6, [2100] * 10) == 4.2
    assert app.first_window(6, [0] * 10) == 6


def test_recovery_isolated_by_mode_and_slow_reset(monkeypatch):
    times = {"auto": [], "remote": []}
    monkeypatch.setattr(app, "first_times", times)
    reply = {
        "status": "answered",
        "answer": "approved",
        "mode": "openrouter",
        "provider_attempts": 1,
        "provider_ms": 1225,
    }
    app.remember_window("auto", dict(reply, fallback=True))
    app.remember_window("auto", dict(reply, status="blocked"))
    assert times["auto"] == []
    app.remember_window("auto", reply)
    assert times == {"auto": [1225], "remote": []}
    app.remember_window("auto", dict(reply, provider_attempts=2, retry_reason="slow"))
    assert times["auto"] == []
