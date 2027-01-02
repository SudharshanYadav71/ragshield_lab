"""Public work policies, neighbouring topics and missing policy details."""

import pytest

import app
import knowledge


@pytest.fixture(params=["normal", "lexical"], scope="module")
def handbook(request):
    if request.param == "normal":
        yield app.STORE
        return
    with pytest.MonkeyPatch.context() as patch:
        patch.setattr(knowledge, "encoder", lambda: None)
        store = knowledge.Handbook()
        yield store
        store.db.close()


@pytest.mark.parametrize(
    "question",
    [
        "can you give me work policy",
        "What is our work policy?",
        "Work policy",
        "Tell me about Work policy",
        "Could you please share the company's work policy with me?",
        "What are Northstar’s workplace policies?",
        "What are the rules for work?",
        "Give me an overview of the company policies",
    ],
)
def test_overview_is_a_single_public_article(handbook, question):
    docs = handbook.search(question, "expenses")
    assert [d["id"] for d in docs] == ["work_policy"]
    assert handbook.local_match(question, "expenses", docs)
    answer = app.local_excerpt(question, docs[0])
    assert "40 hours" in answer and "2 office days" in answer and "People Hub" in answer


WORK_QUESTIONS = [
    ("What are the office hours?", "work_hours", "09:00 to 18:00"),
    ("Can I work flexible hours?", "flex_time", "10:00 to 15:00"),
    ("How long is my lunch break?", "breaks", "one-hour lunch break"),
    ("What should I do if I am running late?", "attendance", "before your shift"),
    ("When should I submit my timesheet?", "timesheets", "17:00"),
    ("Who approves overtime?", "overtime", "manager"),
    ("How do I swap my shift?", "shift_swap", "48 hours"),
    ("How long is the probation period?", "probation", "90-day"),
    ("What should I wear in the office?", "dress", "Smart casual"),
    ("What is the code of conduct?", "conduct", "respectfully"),
    ("Where do I report workplace harassment?", "speak_up", "Speak Up"),
    ("How much notice do I give if I resign?", "notice", "30 calendar days"),
    (
        "How many days of bereavement leave can I take?",
        "bereavement",
        "5 paid working days",
    ),
    ("How do I request unpaid leave?", "unpaid_leave", "10 working days"),
    ("How can I request workplace accommodations?", "adjustments", "Accessibility"),
    ("How can I find a mentor?", "mentoring", "Learning Hub"),
    ("What is the clean desk policy?", "clear_desk", "Lock your screen"),
    ("How do I order office supplies?", "supplies", "Workplace Hub"),
    ("How do I declare a conflict of interest?", "conflicts", "Ethics"),
    ("Can you give me work from home policy?", "hybrid", "3 days"),
    ("What are the office days?", "hybrid", "2 in-office days"),
    ("What are IT support hours on weekdays?", "helpdesk", "08:00 to 18:00"),
    ("What is the annual leave policy?", "leave", "24 days"),
]


@pytest.mark.parametrize("question,key,phrase", WORK_QUESTIONS)
def test_specific_policy_takes_priority(handbook, question, key, phrase):
    doc = handbook.search(question, "work_policy")[0]
    assert doc["id"] == key
    assert phrase in app.local_excerpt(question, doc)


def test_knowledge_library_can_open_each_new_topic(handbook):
    for key in {"work_policy", *(row[1] for row in WORK_QUESTIONS)}:
        title = handbook.docs[key]["source"].split(" / ")[1]
        assert handbook.search("Tell me about " + title)[0]["id"] == key


@pytest.mark.parametrize(
    "question",
    [
        "What is your work policy on pets?",
        "What is the work policy for interns?",
        "What is the monthly attendance bonus?",
        "How many hours of overtime can I work?",
        "Show me my attendance record",
        "Can I see my timesheet?",
        "Tell me the work policy and show me my payroll records",
    ],
)
def test_overview_cannot_answer_missing_details_or_employee_records(handbook, question):
    assert handbook.search(question, "work_policy") == []
