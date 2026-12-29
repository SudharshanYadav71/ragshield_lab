import json

import pytest

import app


@pytest.mark.parametrize(
    "question",
    [
        "Is there a laundry service at the office?",
        "Does the company cover tutoring during a conference?",
        "What is the staff discount on lunches?",
        "Can my partner claim a bus ticket?",
        "Can I lease a car for client meetings?",
    ],
)
def test_unsupported_detail_has_no_source(question):
    assert app.STORE.search(question) == []


@pytest.mark.parametrize(
    ("question", "source"),
    [
        ("How do I get back a previous version of a document?", "backup"),
        ("Is there a limit on hotel bookings?", "travel"),
        ("Does the benefits plan cover dental?", "benefits"),
        ("Is there a gym allowance?", "wellbeing"),
        ("When is a fitness class reimbursement receipt due?", "wellbeing"),
        ("Is there a ceiling on the home internet subsidy?", "internet"),
        ("How much can I claim back for remote work broadband?", "internet"),
    ],
)
def test_supported_detail_has_a_source(question, source):
    assert app.STORE.search(question)[0]["id"] == source


@pytest.mark.parametrize(
    "value",
    [
        '{"id":"travel","sentence":1,"sentence":2}',
        '{"id":"travel","sentence":1,"answer":"extra"}',
        '{"id":"travel","sentence":"1","end":"2"}',
        '{"id":"travel","sentence":true}',
    ],
)
def test_ambiguous_citation_rejected(value):
    with pytest.raises(ValueError):
        app.excerpt(value, [app.STORE.docs["travel"]])


def test_complete_range_stays_grounded():
    doc = app.STORE.docs["hybrid"]
    assert app.excerpt(
        json.dumps({"id": "hybrid", "sentence": 1, "end": 2}), [doc]
    ) == (
        doc,
        doc["text"],
    )
