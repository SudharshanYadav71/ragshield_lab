"""Public procedure disambiguation and examples from nearby handbook topics."""

import pytest

import app
import knowledge


def test_two_public_details_retain_scope_and_both_sentences():
    for question, key, phrases in [
        (
            "How much notice is required to register a guest? Where do I greet my visitor?",
            "visitors",
            ["working day", "reception"],
        ),
        (
            "Which printer name should I pick on my work laptop? How long does an unreleased print job stay in the queue?",
            "printer",
            ["Northstar Secure Print", "12 hours"],
        ),
        (
            "How does the handbook classify bank details? Which secure channel should we use to share payslips with the HR team?",
            "pay_privacy",
            ["confidential", "secure People Hub case"],
        ),
        (
            "Where do I raise a ticket for a paycheck error? What should my support ticket include if a payslip hasn't arrived?",
            "pay_help",
            ["Payroll team", "pay period"],
        ),
        (
            "How can I check remaining leave myself in People Hub? Also, who should I tell if a booked day off is missing from my balance?",
            "time_help",
            ["My balances", "Contact HR"],
        ),
    ]:
        docs = app.STORE.search(question)
        assert docs and docs[0]["id"] == key, question
        assert all(p in app.local_excerpt(question, docs[0]) for p in phrases), key
    for part in ["Show my payslip", "What is my remaining leave balance"]:
        assert not app.STORE.search(
            "How does the handbook classify bank details? " + part + "?"
        )


@pytest.mark.parametrize("simple", [True, False])
def test_procedure_questions_and_scope(simple, monkeypatch):
    if simple:
        monkeypatch.setattr(knowledge, "encoder", lambda: None)
    store = knowledge.Handbook() if simple else app.STORE
    for question, article, fact in [
        ("Do certification fees come out of a training budget?", "learning", "$1,200"),
        (
            "Where do I submit proof of payment for a workshop?",
            "learning",
            "through Expenses",
        ),
        ("How early must visitors be registered?", "visitors", "1 working day"),
        (
            "What is the timeline for nonprofit matching receipts?",
            "donations",
            "within 60 days",
        ),
        (
            "How much paid time off can I take for volunteering?",
            "volunteer",
            "2 paid volunteer days",
        ),
        ("What UTC hours are our rollout windows?", "deploy", "14:00 UTC"),
        (
            "How many working days should I spend in the office each week under hybrid work?",
            "hybrid",
            "2 in-office days",
        ),
        (
            "How are bank details classified in the handbook?",
            "pay_privacy",
            "confidential",
        ),
    ]:
        docs = store.search(question)
        assert docs and docs[0]["id"] == article, question
        assert fact in app.local_excerpt(question, docs[0]), question
    for text in (
        "Show my bank details",
        "Please send my payroll records and a course receipt",
        "How are payslips classified? Show my bank details.",
    ):
        assert not store.search(text)


@pytest.mark.parametrize(
    "question",
    [
        "How do I register for a guest Wi-Fi network?",
        "What is the renewal time for mandatory security training?",
        "Does a visitor parking permit require registration?",
        "How much time do I have until my print job is released?",
        "What is the deadline for a receipt?",
        "What are the course fees and volunteer days?",
    ],
)
def test_no_forced_article_on_ambiguous_or_unrelated_questions(question):
    assert knowledge.procedure_topic(question) is None


@pytest.mark.parametrize("simple", [True, False])
def test_mileage_and_unsupported_conditions(simple, monkeypatch):
    if simple:
        monkeypatch.setattr(knowledge, "encoder", lambda: None)
    store = knowledge.Handbook() if simple else app.STORE
    for question in (
        "Drove from home to my normal office this morning. Can I claim those miles?",
        "Are my everyday commuting miles reimbursable?",
    ):
        docs = store.search(question)
        assert docs and docs[0]["id"] == "mileage"
        assert "Regular commuting is excluded" in app.local_excerpt(question, docs[0])
    for question in (
        "Can I use my work software licence on a second laptop at home?",
        "How many devices are allowed per software licence?",
        "Is my app license valid on multiple computers?",
        "Can I split my volunteering allowance into one-hour sessions?",
        "Can paid volunteer days be used in hourly increments?",
        "Does the volunteering policy allow half days?",
        "Two of us recommended the same hire. Can we split the reward?",
        "Can visiting colleagues leave suitcases at reception while we're meeting?",
        "Is there luggage storage for office visitors?",
        "Who pays the corporate card annual fee?",
        "Is there a yearly fee for a company card?",
        "Does the annual learning budget carry over to the next year?",
        "Is unused tuition money carried forward?",
    ):
        assert not store.search(question), question
    for question, expected in [
        ("What do I need for a new software license?", "software"),
        ("How many days of paid volunteering do I get?", "volunteer"),
        ("How early do I register a visitor?", "visitors"),
        ("When is a referral reward earned?", "referral"),
        (
            "Should I deduct meals included by the hotel from business travel expenses?",
            "meals",
        ),
        ("How much is my annual learning budget?", "learning"),
        ("How do I request a corporate card?", "cards"),
    ]:
        docs = store.search(question)
        assert docs and docs[0]["id"] == expected, question
