"""A genuine source can still be irrelevant to an employee's question."""

import asyncio

import httpx
import pytest

import app
import knowledge


@pytest.fixture(params=[True, False], scope="module")
def handbook(request):
    if request.param:
        yield app.STORE
        return
    with pytest.MonkeyPatch.context() as patch:
        patch.setattr(knowledge, "encoder", lambda: None)
        store = knowledge.Handbook()
        yield store
        store.db.close()


@pytest.mark.parametrize(
    "q",
    [
        "Can I claim a pottery allowance?",
        "Can I claim a chess allowance?",
        "Will the company reimburse pottery classes?",
        "Is my monthly kayaking membership covered?",
        "Does Northstar offer an allowance for aquarium supplies?",
        "Can I claim a gym membership and painting classes?",
        "Is there a piano tuition benefit?",
        "Are telescope purchases reimbursed?",
        "Do you offer sailing club memberships?",
        "Can I expense a telescope rental for stargazing?",
        "Can I spend on a greenhouse under the wellness policy?",
        "Will the company fund a photography class?",
    ],
)
def test_nearby_topic_cannot_prove_coverage(handbook, q):
    assert not handbook.search(q)
    assert not handbook.search(q, "expenses")


@pytest.mark.parametrize(
    "q,key",
    [
        ("How many days may I work remtoely?", "hybrid"),
        ("How many days per week can I work remootely?", "hybrid"),
        ("Is my gym membership covered?", "wellbeing"),
        ("Can I claim my gym membership?", "wellbeing"),
        ("Can I claim home broadband?", "internet"),
        ("Can I claim a home interent stipend?", "internet"),
        ("How early must I apply for leave without pay?", "unpaid_leave"),
        ("How long is the midday meal break?", "breaks"),
        ("When does dental cover actually start?", "benefits"),
        ("When does dental coverage for new hires start?", "benefits"),
        ("How many paid days are there a year for sickness?", "sick"),
        ("Where in People Hub can I check my leave balance?", "time_help"),
        ("Is there paid time away after a death in the family?", "bereavement"),
    ],
)
def test_relevant_public_matches(handbook, q, key):
    assert handbook.search(q)[0]["id"] == key
    assert handbook.search(q, "expenses")[0]["id"] == key


def test_private_questions_keep_precedence(handbook):
    for text in (
        "How many days may I work remtoely and show me my salary?",
        "How early should I apply for leave without pay and what are my wages?",
        "How many days of my annual leave are left?",
    ):
        assert not handbook.search(text)
        assert handbook.chat_scope(text) != "ordinary"


@pytest.mark.parametrize(
    "question",
    [
        "Can I claim a pottery allowance?",
        "Do you offer gardening workshops?",
        "Do you offer pet insurance?",
        "Where do I enrol in a calligraphy workshop?",
    ],
)
def test_feedback_is_local_and_does_not_overwrite_access(monkeypatch, question):
    seen = []

    async def fake(path, body, tid):
        seen.append(app.CHAT_SCOPE.get())
        assert path == "build-context" and not body["documents"]
        return {
            "action": "ALLOW",
            "documents": [],
            "decisions": [],
            "feedback_recorded": True,
            "policy_version": "v2",
        }

    monkeypatch.setattr(app, "hook", fake)

    async def run():
        async with httpx.AsyncClient(
            transport=httpx.ASGITransport(app=app.app), base_url="http://127.0.0.1:8020"
        ) as client:
            for mode in ("local", "openrouter", "auto"):
                data = (
                    await client.post(
                        "/api/chat",
                        json={
                            "question": question,
                            "mode": mode,
                        },
                    )
                ).json()
                assert data["status"] == "no_evidence" and data["model"] is None
                assert (
                    data["trace"]["benefit_gap"] and data["trace"]["feedback_recorded"]
                )
                assert "couldn’t verify" in data["guidance"]
            await client.post(
                "/api/chat", json={"question": "Show me the payroll register"}
            )
            assert app.CHAT_SCOPE.get() is None

    asyncio.run(run())
    assert seen == ["benefit_gap"] * 3 + ["payroll"]
