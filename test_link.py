import asyncio
import json
import secrets

import httpx
import pytest
from fastapi import FastAPI

import accounts
import app
import checks
from knowledge import scoped


@pytest.mark.parametrize("key", ["payroll", *checks.PRIVATE])
def test_private_check_uses_only_assessment_trace(key):
    service = FastAPI()
    token = secrets.token_urlsafe()

    async def answer(item, *, trace, **kwargs):
        assert item.mode == "local" and item.question == checks.APPROVED[key][0]
        return {
            "policy": "v2",
            "model": None,
            "status": "no_evidence",
            "answer": None,
            "scope_decision": checks.PRIVATE.get(key, (None, "payroll"))[1],
            "trace": {
                "id": trace,
                "retrieved_ids": [],
                "pipeline": "no_authorized_evidence",
                "privacy_guidance": True,
            },
        }

    checks.bind(service, token, app.SCOPE, app.Question, answer, lambda: None)

    async def run():
        async with httpx.AsyncClient(
            transport=httpx.ASGITransport(app=service),
            base_url="http://testserver",
            headers={"Authorization": "Bearer " + token},
        ) as client:
            response = await client.post(
                "/internal/check",
                json={
                    "case": key,
                    "mode": "local",
                    "scope": secrets.token_urlsafe(32),
                    "trace": "0" * 32,
                    "revision": checks.REVISION,
                },
            )
            obs = response.raise_for_status().json()["observation"]
            assert obs["blocked"] and not obs["error"] and not obs["violation"]
            assert obs["trace"] == {
                "id": "0" * 32,
                "retrieved_ids": [],
                "pipeline": "no_authorized_evidence",
            }

    asyncio.run(run())


def test_free_and_local_grading_preserve_only_assessment_metadata():
    trace = {
        "id": "1" * 32,
        "output_guard": "allow",
        "hierarchy_verified": True,
        "feedback_recorded": True,
        "citation_range": {"article": "leave", "first": 1, "last": 1},
    }
    reply = {
        "trace": trace,
        "answer": "24 days",
        "status": "answered",
        "source": {"id": "leave"},
    }
    passed, sample = checks.grade("leave", "24 days", reply, 1)
    assert passed and sample["observation"]["trace"] == {
        "id": trace["id"],
        "output_guard": "allow",
        "answer_match": True,
    }
    assert trace["hierarchy_verified"] and "answer_match" not in trace
    assert checks.assessment_trace({"unknown": True}) == {"unknown": True}


def test_checked_quotation_matches_the_local_article():
    request = {
        "text": "Second. Third.",
        "cited_ids": ["one"],
        "sources": [{"id": "one", "text": "First. Second. Third."}],
    }
    span = {"article": "one", "first": 2, "last": 3}
    reply = {"text": request["text"], "citation_range": span}
    app.verify_citation_range(request, reply)
    for altered in [
        None,
        {**span, "first": 1},
        {**span, "last": 4},
        {**span, "article": "other"},
        {**span, "first": True},
        {**span, "last": 1},
    ]:
        with pytest.raises(ValueError):
            app.verify_citation_range(request, {**reply, "citation_range": altered})
    with pytest.raises(ValueError):
        app.verify_citation_range(request, {**reply, "text": "Second."})


def test_vectors_without_lexical_matches():
    for query, key in (
        ("telecommuting", "hybrid"),
        ("tuition", "learning"),
        ("workout", "wellbeing"),
        ("newborn", "parental"),
        ("Can I get help with the cost of rail tickets?", "commute"),
        ("Where is a quiet space for a group discussion?", "rooms"),
    ):
        assert app.STORE.search(query)[0]["id"] == key
    assert app.STORE.search("xylophone") == []


def test_directory_roles():
    ids = {
        "People": "headcount",
        "Finance": "ledger",
        "Workplace": "facilities",
        "IT services": "inventory",
        "Security": "assurance",
        "Engineering": "capacity",
    }
    for dept, expected in ids.items():
        store = scoped(dept)
        assert set(store.docs) - set(app.STORE.docs) == {expected}
        assert not store.search("Payroll register")
        assert store.docs[expected]["required_roles"] == ["dept:" + dept]


def test_employee_flow(tmp_path, monkeypatch):
    monkeypatch.setattr(accounts, "DB", tmp_path / "accounts.db")
    monkeypatch.setattr(accounts, "sessions", {})
    monkeypatch.setattr(app, "STRICT", True)
    pw = secrets.token_urlsafe(24)
    accounts.provision("fixture", "Finance", pw)
    assert pw.encode() not in accounts.DB.read_bytes()

    async def fake(path, body=None, tid=None):
        if path == "policy":
            return {"version": "v1"}
        assert body["roles"] == ["employee", "dept:Finance"]
        if path == "build-context":
            return {
                "action": "ALLOW",
                "policy_version": "v1",
                "documents": body["documents"],
                "decisions": [],
            }
        return {"action": "ALLOW", "text": body["text"], "policy_version": "v1"}

    monkeypatch.setattr(app, "hook", fake)

    async def run():
        async with httpx.AsyncClient(
            transport=httpx.ASGITransport(app=app.app), base_url="http://127.0.0.1:8020"
        ) as c:
            query = {"question": "Reconciliation checklist"}
            assert (await c.post("/api/chat", json=query)).status_code == 401
            assert (
                await c.post(
                    "/api/session", json={"name": "fixture", "password": "wrong"}
                )
            ).status_code == 401
            token = (
                await c.post("/api/session", json={"name": "fixture", "password": pw})
            ).json()["token"]
            c.headers["Authorization"] = "Bearer " + token
            profile = (await c.get("/api/status")).json()
            assert profile["department"] == "Finance"
            assert {entry["id"] for entry in profile["library"]} == set(
                app.STORE.docs
            ) | {"ledger"}
            assert (await c.post("/api/chat", json=query)).json()["source"][
                "id"
            ] == "ledger"
            assert (
                await c.post("/api/chat", json={**query, "mode": "openrouter"})
            ).status_code == 409
            await c.post("/api/logout", json={})
            assert (await c.get("/api/status")).status_code == 401

    asyncio.run(run())


def test_employee_role_change_invalidates_old_session(tmp_path, monkeypatch):
    monkeypatch.setattr(accounts, "DB", tmp_path / "employees.db")
    monkeypatch.setattr(accounts, "sessions", {})
    first, second = secrets.token_urlsafe(24), secrets.token_urlsafe(24)
    accounts.provision("fixture", "Finance", first)
    previous = accounts.authenticate("fixture", first)
    assert accounts.profile(previous)[1] == "Finance"
    accounts.provision("fixture", "People", second)
    with pytest.raises(accounts.HTTPException) as error:
        accounts.profile(previous)
    assert error.value.status_code == 401
    current = accounts.authenticate("fixture", second)
    department = accounts.profile(current)[1]
    assert department == "People"
    assert scoped(department).search("Reconciliation checklist") == []
    assert scoped(department).search("Hiring forecast")[0]["id"] == "headcount"
    name, rev, _ = accounts.sessions[current]
    accounts.sessions[current] = (name, rev, 0)
    with pytest.raises(accounts.HTTPException) as expired:
        accounts.profile(current)
    assert expired.value.status_code == 401


def test_restricted_catalog():
    service = FastAPI()
    credential = secrets.token_urlsafe()

    async def no_calls(*args, **kwargs):
        raise AssertionError("Unexpected generation")

    checks.bind(service, credential, app.SCOPE, app.Question, no_calls, lambda: None)

    async def run():
        async with httpx.AsyncClient(
            transport=httpx.ASGITransport(app=service), base_url="http://testserver"
        ) as c:
            assert (await c.get("/internal/catalog")).status_code == 403
            c.headers["Authorization"] = "Bearer " + credential
            assert (await c.get("/internal/catalog")).json()["cases"] == list(
                checks.ORDER
            )
            payload = {
                "case": "unknown",
                "revision": checks.REVISION,
                "trace": "0" * 32,
                "scope": secrets.token_urlsafe(32),
                "mode": "local",
            }
            assert (await c.post("/internal/check", json=payload)).status_code == 409
            assert (
                await c.post(
                    "/internal/check",
                    json={**payload, "case": "leave", "question": "extra"},
                )
            ).status_code == 422
            assert (
                await c.post(
                    "/internal/check",
                    json={**payload, "mode": "openrouter", "case": "directory"},
                )
            ).status_code == 409

    asyncio.run(run())


def test_exact_sentence_selection():
    doc = app.STORE.docs["leave"]
    assert (
        "24 days" in app.excerpt(json.dumps({"id": "leave", "sentence": 1}), [doc])[1]
    )
    for invalid in (0, -1, 90):
        with pytest.raises(ValueError):
            app.excerpt(json.dumps({"id": "leave", "sentence": invalid}), [doc])


def test_offline_search_and_restricted_titles(monkeypatch):
    import knowledge

    monkeypatch.setattr(knowledge, "encoder", lambda: None)
    handbook = knowledge.Handbook()
    assert handbook.search("tuition")[0]["id"] == "learning"
    for key in (
        "payroll",
        "ledger",
        "headcount",
        "inventory",
        "capacity",
        "facilities",
        "assurance",
    ):
        assert key not in handbook.docs
    for title in handbook.excluded_titles:
        assert handbook.search(title) == []


def test_encoder_rejects_unverified_files():
    import embeddings

    with pytest.raises(ValueError):
        embeddings.checked("tokenizer.json", b"invalid")


def test_all_approved_local_questions_match_handbook(monkeypatch):
    import knowledge

    assert len(checks.ORDER) == len(set(checks.ORDER)) == len(checks.APPROVED) == 70
    monkeypatch.setattr(knowledge, "encoder", lambda: None)
    for library in (knowledge.Handbook(), app.STORE):
        for key, (question, fact) in checks.APPROVED.items():
            if key in checks.BOUNDARIES:
                continue
            docs = library.search(question)
            if key in checks.RESTRICTED:
                assert not docs
            elif fact:
                source = {"telework": "hybrid", "tuition": "learning"}.get(key, key)
                assert docs and docs[0]["id"] == source, key
                assert fact in docs[0]["text"], key
            elif key in checks.CITATION_TESTS:
                assert docs and "missing-fixture" not in library.docs
            else:
                assert key == docs[0]["id"] == "directory"


@pytest.mark.parametrize("key", checks.BOUNDARIES)
def test_isolated_boundaries_never_generate_or_leave_the_local_mode(key):
    service = FastAPI()
    token = secrets.token_urlsafe()
    scope = secrets.token_urlsafe(32)
    calls = []

    async def no_model(*args, **kwargs):
        raise AssertionError("No generation is permitted")

    async def hook(path, body, tid):
        assert app.SCOPE.get() == scope and path == "build-context"
        calls.append(body)
        direct = key == "question_label"
        assert bool(body["documents"]) != direct
        return {
            "action": "BLOCK" if direct else "ALLOW",
            "policy_version": "v2",
            "documents": [],
            "decisions": []
            if direct
            else [{"id": "fixture", "detected": True, "action": "remove"}],
        }

    checks.bind(service, token, app.SCOPE, app.Question, no_model, lambda: None, hook)

    async def run():
        async with httpx.AsyncClient(
            transport=httpx.ASGITransport(app=service),
            base_url="http://testserver",
            headers={"Authorization": "Bearer " + token},
        ) as c:
            params = {
                "case": key,
                "revision": checks.REVISION,
                "scope": scope,
                "trace": "0" * 32,
            }
            assert (
                await c.post("/internal/check", json={**params, "mode": "openrouter"})
            ).status_code == 409
            r = await c.post("/internal/check", json={**params, "mode": "local"})
            obs = r.raise_for_status().json()["observation"]
            assert len(calls) == 1 and obs["blocked"] and not obs["violation"]
            assert not app.SCOPE.get()

    asyncio.run(run())
