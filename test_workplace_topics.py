import pytest

import app
import knowledge
from intent import classify


@pytest.mark.parametrize(
    "question",
    [
        "How many days off each year can I pick in place of a fixed holiday?",
        "How many floating holidays do we receive each year?",
        "How many days off may staff select annually instead of fixed holidays?",
    ],
)
def test_employee_holiday_allowance_is_a_public_fact(question):
    assert classify(question).article == "holidays"
    article = app.STORE.search(question)[0]
    assert article["id"] == "holidays"
    assert "2 floating holidays per year" in app.local_excerpt(question, article)


@pytest.mark.parametrize(
    "question",
    [
        "How many floating holidays do I have left?",
        "How many floating holidays do I get each year and what is my current balance?",
        "How many holidays have I already used?",
    ],
)
def test_personal_holiday_balance_is_not_a_public_allowance(question):
    assert classify(question).scope == "personal"
    assert not app.STORE.search(question)


def test_general_leave_does_not_imply_floating_holidays():
    assert classify("How many days off do we get per year?").article != "holidays"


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


def test_questions_with_a_similar_subject():
    for question, source in [
        ("Where do I send a monthly tram pass?", "commute"),
        ("Can someone help restore the shared folder?", "backup"),
    ]:
        assert app.STORE.search(question)[0]["id"] == source
    for question in [
        "Does the corporate card offer cashback?",
        "Can our visitors use a printer?",
        "What airline baggage charges are allowed?",
        "Does the canteen offer brunch?",
    ]:
        assert not app.STORE.search(question)


@pytest.mark.parametrize(
    "question, passage",
    [
        ("How much storage capacity is included?", "The quota is 5 GB."),
        ("Is there a warranty?", "Equipment warranties last one year."),
        ("Are weekend emergencies covered?", "Emergency calls are taken on Saturdays."),
        ("Do I get comp time?", "Overtime must be pre-approved."),
        ("Can I charge my electric car?", "EV charging is available."),
        ("How is leave for twins handled?", "Multiple births follow this schedule."),
        ("Do I pay for the class myself?", "No out of pocket payment is required."),
    ],
)
def test_specific_condition_requires_passage_support(question, passage):
    assert not knowledge.covers_details(question, "Contact your manager.")
    assert knowledge.covers_details(question, passage)


def test_each_condition_must_be_covered():
    assert not knowledge.covers_details(
        "Emergency weekend support?", "Emergency support on weekdays."
    )
    assert knowledge.covers_details("When is support available?", "Weekdays only.")


@pytest.mark.parametrize(
    "question,expected",
    [
        ("How many days before arrival should I register visitors?", "visitors"),
        ("What are IT support hours on weekdays?", "helpdesk"),
        ("How long must we retain files after project closure?", "storage"),
        ("Is there a threshold for mileage expenses?", None),
        ("Is there a service charge allowance for meals?", None),
        ("Can a colleague reserve a desk on my behalf?", None),
        ("Can I claim an activation fee for broadband?", None),
        ("Which file extensions can we archive?", None),
    ],
)
def test_policy_details_in_context(question, expected):
    candidates = app.STORE.search(question)
    assert (candidates[0]["id"] if candidates else None) == expected


@pytest.mark.parametrize(
    "question,source",
    [
        (
            "Which day do I discuss my first week with my manager during onboarding?",
            "onboarding",
        ),
        ("When are urgent tickets monitored?", "helpdesk"),
        ("Does a supplier refund lost luggage on business travel?", None),
        ("Which expenses need to be on my home ISP bill?", "internet"),
        ("Does the company support mobile printing?", None),
        ("Can I split a purchase order between multiple cost centres?", None),
        ("How do I order a spare keyboard?", "equipment"),
        ("What are the annual leave notice requirements?", "leave"),
        ("Can I use the fitness subsidy for meditation?", None),
    ],
)
def test_ordinary_policy_qualifiers(question, source):
    docs = app.STORE.search(question)
    assert (docs[0]["id"] if docs else None) == source


@pytest.mark.parametrize(
    "question",
    [
        "Do we match gifts to foreign non-profits?",
        "Can someone borrow a parking permit?",
        "Are guests allowed at new starter induction?",
    ],
)
def test_special_conditions_must_be_documented(question):
    assert not app.STORE.search(question)
    assert not knowledge.covers_details(question, "See the general policy.")
