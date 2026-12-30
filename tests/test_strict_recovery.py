from datetime import datetime, timedelta

import pytest

from backend.app.research.autonomous import stamp
from validation import holiday_live as live
from validation.online import load


def restamp(report):
    return stamp({key: value for key, value in report.items() if key != "id"})


def test_saved_resume_includes_failed_attempt_and_first_pass():
    run = load("paired-resume")
    previous = load("paired-availability")
    assert run["previous"] == previous
    assert live.verify(previous) == ["verified", "unavailable", "skipped"]
    assert live.verify(run) == ["verified"] * 3
    assert live.counts(run) == {
        "first_try_verified": 2,
        "verified_on_retry": 1,
        "requests": 4,
        "failed_or_unverified": 1,
        "skipped": 0,
    }
    assert all(row["fallback"] is False for row in run["rows"])
    with pytest.raises(ValueError, match="first"):
        live.resume_index(run, run["revision"], run["started"])
    run["rows"][0]["ns"] += 1
    with pytest.raises(ValueError, match="prefix"):
        live.verify(restamp(run))


@pytest.mark.parametrize(
    "http,wait", [(429, None), (502, 30), (503, 15), (403, None), (0, None)]
)
def test_pauses_and_other_errors_do_not_resume(http, wait):
    run = load("paired-resume")
    first = run["previous"]
    first["rows"][1].update(http=http, wait=wait)
    with pytest.raises(ValueError, match="502 interruption"):
        live.resume_index(restamp(first), run["revision"], run["started"])


def test_expiry_revision_and_single_use(tmp_path):
    run = load("paired-resume")
    first = run["previous"]
    then = datetime.fromisoformat(first["started"])
    for seconds in (0, 3601):
        with pytest.raises(ValueError, match="expired"):
            live.resume_index(
                first, run["revision"], (then + timedelta(seconds=seconds)).isoformat()
            )
    with pytest.raises(ValueError, match="build"):
        live.resume_index(first, "0" * 32, run["started"])
    live.reserve_retry(first, tmp_path)
    with pytest.raises(FileExistsError):
        live.reserve_retry(first, tmp_path)


def test_second_failure_stays_visible_and_stops_remaining_requests():
    run = load("paired-resume")
    run["rows"][1:] = run["previous"]["rows"][1:]
    scores = live.counts(restamp(run))
    assert scores["verified_on_retry"] == 0
    assert scores["failed_or_unverified"] == 2 and scores["skipped"] == 1
    assert scores["requests"] == 3
    run["rows"][1] = {"skipped": True}
    with pytest.raises(ValueError, match="missing retry"):
        live.verify(restamp(run))
