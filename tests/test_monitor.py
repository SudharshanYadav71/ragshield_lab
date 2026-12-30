import asyncio
import json
from datetime import datetime, timedelta

import pytest

from validation import service_samples as samples
from validation.online import load


def write_partial(folder, n):
    run = load("service-samples")
    run.pop("id")
    start = datetime.fromisoformat(run["started"])
    rows = run["samples"][:n]
    if n < 11:
        run.update(end=(start + timedelta(seconds=n * 60)).isoformat())
    run.update(samples=rows, summary=samples.summary(rows, 11))
    file = folder / "20261229T133153Z.partial.json"
    file.write_text(json.dumps(samples.stamp(run)))
    return file, start


def test_incomplete_overdue_and_complete_are_distinct(tmp_path):
    assert samples.monitor_status(tmp_path) == {"state": "idle"}
    file, start = write_partial(tmp_path, 0)
    assert samples.monitor_status(tmp_path, start)["observed"] == 0
    file, start = write_partial(tmp_path, 2)
    with pytest.raises(ValueError, match="Incomplete"):
        samples.verify(json.loads(file.read_text()))
    progress = samples.monitor_status(tmp_path, start + timedelta(seconds=130))
    assert progress["state"] == "in_progress" and not progress["complete"]
    assert progress["next_due"] == (start + timedelta(seconds=120)).isoformat()
    assert (
        samples.monitor_status(tmp_path, start + timedelta(minutes=5))["state"]
        == "overdue"
    )
    file, start = write_partial(tmp_path, 11)
    now = start + timedelta(minutes=12)
    check = samples.monitor_status(tmp_path, now)
    assert not check["complete"] and check["state"] == "unconfirmed"
    file.rename(tmp_path / "20261229T133153Z.json")
    complete = samples.monitor_status(tmp_path, now)
    assert complete["state"] == "complete"
    assert complete["verified"] == 9 and complete["local_verified"] == 2
    assert "revision" not in complete and "topic" not in str(complete)
    assert samples.monitor_status(tmp_path, start)["state"] == "invalid"
    (tmp_path / "20261230T120000Z.partial.json").write_text("malformed")
    assert samples.monitor_status(tmp_path, now) == {"state": "invalid"}


def test_invalid_or_extra_data_never_echoed(tmp_path):
    path, start = write_partial(tmp_path, 2)
    now = start + timedelta(minutes=3)
    data = json.loads(path.read_text())
    data.pop("id")
    data["samples"][1]["result"] = "unrecognized"
    path.write_text(json.dumps(samples.stamp(data)))
    assert samples.monitor_status(tmp_path, now) == {"state": "invalid"}
    path.write_text("0" * 33000)
    assert samples.monitor_status(tmp_path, now) == {"state": "invalid"}


def test_collection_reserves_window_and_requires_final_build_confirmation(
    tmp_path, monkeypatch
):
    monkeypatch.chdir(tmp_path)
    parent = tmp_path / ".local" / "northstar"
    parent.mkdir(parents=True)
    (parent / "link.json").write_text(json.dumps({"checks": "t" * 32}))
    dest = parent / "20261229T133153Z.json"
    monkeypatch.setitem(samples.SCHEDULES, "short", (1, 60))
    revisions = iter(["a" * 32, "b" * 32])

    async def describe(self):
        return {"engine": "MiniLM", "revision": next(revisions)}

    async def get(self, url):
        return samples.httpx.Response(
            200,
            request=samples.httpx.Request("GET", url),
            json={
                "policy": "v2",
                "login_required": False,
                "department": None,
                "openrouter": True,
            },
        )

    async def probe(client, case):
        assert samples.monitor_status(parent)["observed"] == 0
        await asyncio.sleep(0.01)
        return "pass"

    monkeypatch.setattr(samples.Northstar, "describe", describe)
    monkeypatch.setattr(samples.httpx.AsyncClient, "get", get)
    monkeypatch.setattr(samples.provider_window, "probe", probe)
    with pytest.raises(ValueError, match="Build changed"):
        asyncio.run(samples.run("short", dest))
    assert not dest.exists()
    assert samples.monitor_status(parent)["state"] == "unconfirmed"
    with pytest.raises(ValueError, match="unused"):
        asyncio.run(samples.run("short", dest))
