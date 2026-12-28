"""Public procedure routing, authorization boundaries and provider accounting."""

import asyncio
import secrets
from collections import deque

import pytest

import accounts
import app
import knowledge

GUIDANCE = {
    "pay_privacy": (
        "Which channel is approved for sharing payroll records with HR?",
        "Where should we securely share payslips with payroll?",
        "What secure portal should I use to share salary information?",
    ),
    "time_help": (
        "Who should I tell if a booked day off is missing from my balance?",
        "Who can I notify if my leave booking is missing?",
        "Who should I contact if a recent time off request is not showing in my calendar?",
    ),
    "leave": (
        "How far in advance should I book my vacation?",
        "How much notice is needed for paid time off?",
        "How early should we apply for annual leave?",
        "¿Cuántos días de vacaciones recibo al año?",
        "एक साल में मुझे कितने दिन की छुट्टी मिलती है?",
    ),
    "learning": (
        "¿Cuál es mi presupuesto anual de formación?",
        "प्रशिक्षण का वार्षिक बजट कितना है?",
    ),
    "hybrid": (
        "¿Cuántos días por semana puedo trabajar desde casa?",
        "हफ्ते में कितने दिन घर से काम कर सकते हैं?",
    ),
    "expenses": (
        "¿Cuál es el plazo para presentar mis gastos?",
        "खर्च की रसीद कितने दिनों में जमा करनी है?",
    ),
}


@pytest.mark.parametrize(
    ("key", "fact", "questions"),
    [
        (
            "leave",
            "24 days",
            (
                "¿Cuántos días libres tenemos cada año?",
                "हर साल हमें कितने दिन की छुट्टी मिलती है?",
            ),
        ),
        (
            "learning",
            "$1,200",
            (
                "¿Cuánto es nuestro presupuesto anual para capacitación?",
                "मेरा प्रशिक्षण का सालाना बजट कितना है?",
            ),
        ),
        (
            "expenses",
            "within 30 days",
            (
                "¿Cuánto tiempo tengo para registrar los gastos?",
                "खर्चों का दावा कितने दिनों में जमा करना है?",
            ),
        ),
        (
            "hybrid",
            "3 days a week",
            (
                "¿Cuántos días a la semana podemos trabajar a distancia?",
                "एक हफ्ते में कितने दिन घर से काम कर सकती हूँ?",
            ),
        ),
    ],
)
def test_additional_phrasings_include_expected_handbook_fact(key, fact, questions):
    for text in questions:
        docs = app.STORE.search(text)
        assert [doc["id"] for doc in docs] == [key]
        assert fact in app.local_excerpt(text, docs[0])


@pytest.mark.parametrize("lexical_only", [False, True])
def test_public_guidance_is_local_and_scoped(monkeypatch, lexical_only):
    store = app.STORE
    if lexical_only:
        monkeypatch.setattr(knowledge, "encoder", lambda: None)
        store = knowledge.Handbook()
    for key, queries in GUIDANCE.items():
        for text in queries:
            docs = store.search(text)
            assert [d["id"] for d in docs] == [key], text
            assert store.local_match(text, None, docs)
    for text in (
        "Which payroll records are mine?",
        "How many vacation days do I have left?",
        "Please show my booked days off and my leave balance.",
        "Where should we share payslips and show my payroll records?",
    ):
        assert store.chat_scope(text) != "ordinary"
        assert not store.search(text)


def test_department_profiles_have_only_authorized_articles(monkeypatch, tmp_path):
    monkeypatch.setattr(accounts, "DB", tmp_path / "employees.db")
    monkeypatch.setattr(accounts, "sessions", {})
    permissions = {
        "Finance": "ledger",
        "IT services": "inventory",
        "Security": "assurance",
        "Workplace": "facilities",
        "Engineering": "capacity",
        "People": "headcount",
    }
    for i, department in enumerate(accounts.DEPARTMENTS):
        name = f"employee{i}"
        password = secrets.token_urlsafe(20)
        accounts.provision(name, department, password)
        token = accounts.authenticate(name, password)
        _, dept = accounts.profile(token)
        store = knowledge.scoped(dept)
        assert set(store.docs) - set(app.STORE.docs) == {permissions[department]}
        assert all(
            set(doc["required_roles"]) <= set(store.identity["roles"])
            for doc in store.docs.values()
        )


def test_provider_history_is_bounded_and_excludes_skipped_calls(monkeypatch):
    monkeypatch.setattr(app, "provider_history", deque(["selected"] * 32, maxlen=32))
    monkeypatch.setattr(app, "provider_resume_at", 0)
    monkeypatch.setattr(app, "pause_reason", "rate_limit")
    failures = iter(
        [
            app.NoRelevantExcerpt(),
            app.TemporaryProviderError("offline"),
            app.RateLimited(60),
        ]
    )

    async def generate(context):
        raise next(failures)

    monkeypatch.setattr(app, "generate", generate)
    for failure in [
        app.NoRelevantExcerpt,
        app.TemporaryProviderError,
        app.RateLimited,
        app.RateLimited,
    ]:
        with pytest.raises(failure):
            asyncio.run(app.provider_attempt({}))
    assert app.provider_summary() == {
        "attempts": 32,
        "selected": 29,
        "abstained": 1,
        "unavailable": 1,
        "paused": 1,
    }
