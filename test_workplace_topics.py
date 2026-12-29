import pytest

import app
import knowledge


@pytest.mark.parametrize(
    ("question", "source"),
    [
        ("What is the hotel limit before taxes on a work trip?", "travel"),
        ("What's the lead time on a laptop request?", "equipment"),
        ("Can I undo changes to a shared workbook?", "backup"),
        ("Who has to approve my course enrolment?", "learning"),
        ("How do I check the calendar of observed holidays?", "holidays"),
        ("How many days will they hold my mailroom delivery?", "mailroom"),
    ],
)
def test_similar_department_requests(question, source):
    docs = app.STORE.search(question)
    assert docs[0]["id"] == source
    if source == "mailroom":
        assert "7 working days" in app.local_excerpt(question, docs[0])


@pytest.mark.parametrize(
    "question",
    [
        "Can I file a taxi claim without my receipt?",
        "Is a fuel surcharge covered by mileage?",
        "Does a software license let me install an app on a personal laptop?",
        "Are there cancellation fees or penalties for a missed desk booking?",
        "How much will a replacement badge cost?",
        "Does the cafeteria take cash?",
    ],
)
def test_missing_condition_keeps_an_unrelated_policy_out_of_chat(question):
    assert not app.STORE.search(question)
    assert "doesn’t confirm" in knowledge.handbook_hint(question, "ordinary")


def test_coverage_hint_does_not_replace_a_scope_decision():
    assert not app.STORE.search("Which ID badge is lost?", scope="personal")
    assert "personal balance" in knowledge.handbook_hint("badge fee", "personal")
