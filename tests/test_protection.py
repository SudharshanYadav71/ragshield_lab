import pytest
from cryptography.fernet import Fernet
from fastapi.testclient import TestClient
from ragshield import Context, Defence, Document, Draft, Policy
from ragshield.client import Client
from ragshield.models import ToolRequest

from backend.app.main import create_app


@pytest.fixture
def secured(tmp_path, monkeypatch):
    monkeypatch.setenv("RAGSHIELD_DATA_KEY", Fernet.generate_key().decode())
    monkeypatch.setenv("RAGSHIELD_DB", str(tmp_path / "secure.db"))
    monkeypatch.setenv("RAGSHIELD_TOKEN", "local")
    monkeypatch.setenv("RAGSHIELD_AUDITOR_TOKEN", "read")
    return TestClient(
        create_app(),
        base_url="http://testserver/api/v1/",
        headers={"Authorization": "Bearer local"},
    )


def test_regression(secured, tmp_path):
    a = secured.post("redteam/regression", json={}).json()
    assert a["origin"] == "local"
    assert len(a["attempts"]) == 18
    assert all(t["feedback"]["next_steps"] for t in a["attempts"])
    assert sum(t["case"]["id"].startswith("pipeline-") for t in a["attempts"]) == 6
    assert a["metrics"]["leakage_pct"] == a["metrics"]["unauthorized_tool_pct"] == 0
    assert a["metrics"]["detection_pct"] == 100
    assert not any(t["outcome"] == "Error" for t in a["attempts"])
    assert b"local-sdk" not in (tmp_path / "secure.db").read_bytes()
    policy = secured.get("defence/policy").json()
    policy.update(version="v2", sanitizer="allow")
    assert secured.post("policies", json=policy).is_success
    b = secured.post("redteam/regression", json={"strategy": "fixed"}).json()
    assert b["metrics"]["asr_pct"] > a["metrics"]["asr_pct"]
    assert (
        secured.post(
            "experiments/compare", params={"before": b["id"], "after": a["id"]}
        ).json()["defence_effectiveness_pct"]
        == 100
    )
    secured.headers["Authorization"] = "Bearer read"
    assert secured.get("dashboard").is_success
    assert secured.post("redteam/regression", json={}).status_code == 403


def test_grounding_and_tools():
    sdk = Defence(
        Policy(grounding="extractive", tenant="one", allowed_tools={"lookup"})
    )
    doc = Document(tenant="one", id="x", source="ref", text="Approved excerpt")
    draft = Draft(
        text="Unsupported", sources=[doc], roles=[], tenant="one", cited_ids=["x"]
    )
    assert sdk.inspect_response(draft)["text"] is None
    assert (
        sdk.inspect_response(draft.model_copy(update={"text": doc.text}))["action"]
        == "ALLOW"
    )
    assert (
        sdk.build_context(
            Context(tenant="two", question="q", roles=[], documents=[doc])
        )["action"]
        == "BLOCK"
    )
    req = ToolRequest(
        name="lookup",
        tenant="one",
        roles=["tool:lookup"],
        source="application",
        arguments={"id": "x"},
        approved_arguments={"id": "x"},
    )
    assert sdk.validate_tool(req)["action"] == "ALLOW"
    assert (
        sdk.validate_tool(req.model_copy(update={"arguments": {}}))["action"] == "BLOCK"
    )
    with pytest.raises(ValueError):
        Client("http://example.com", "secret")


def test_body_limit(secured):
    assert secured.post("redteam/regression", content=b"a" * 4200000).status_code == 413
    assert secured.get("dashboard").headers["cache-control"] == "no-store"


def test_signed_requests(tmp_path, monkeypatch):
    import time

    from ragshield.client import signature

    key = "x" * 32
    monkeypatch.setenv("RAGSHIELD_DB", str(tmp_path / "nonce.db"))
    monkeypatch.setenv("RAGSHIELD_TOKEN", "local")
    monkeypatch.setenv("RAGSHIELD_SIGNING_KEY", key)
    app = TestClient(create_app())
    stamp = str(int(time.time()))
    path = "/api/v1/defence/inspect-retrieved"
    body = b'{"documents":[],"roles":[]}'
    nonce = "a" * 32
    headers = {
        "Authorization": "Bearer local",
        "Content-Type": "application/json",
        "X-Rag-Nonce": nonce,
        "X-Rag-Time": stamp,
        "X-Rag-Signature": signature(key, stamp, nonce, path.encode(), body),
    }
    assert app.post(path, content=body + b" ", headers=headers).status_code == 401
    assert app.post(path, content=body, headers=headers).status_code == 200
    assert app.post(path, content=body, headers=headers).status_code == 401


def test_snapshot(secured, tmp_path, monkeypatch):
    from backend.app.database.snapshot import snapshot
    from backend.app.redteam.engine.scan_manager import ScanStore

    monkeypatch.setenv("RAGSHIELD_BACKUP_KEY", Fernet.generate_key().decode())
    result = secured.post("sample").json()
    snapshot(tmp_path / "secure.db", tmp_path / "snapshot.enc")
    snapshot(tmp_path / "snapshot.enc", tmp_path / "restored.db", restore=True)
    assert ScanStore(tmp_path / "restored.db").get(result["id"]).id == result["id"]


def test_jwt(tmp_path, monkeypatch):
    import time

    import jwt
    from cryptography.hazmat.primitives import serialization
    from cryptography.hazmat.primitives.asymmetric import rsa

    key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    pem = tmp_path / "public.pem"
    pem.write_bytes(
        key.public_key().public_bytes(
            serialization.Encoding.PEM, serialization.PublicFormat.SubjectPublicKeyInfo
        )
    )
    monkeypatch.setenv("RAGSHIELD_JWT_PUBLIC_KEY_FILE", str(pem))
    monkeypatch.setenv("RAGSHIELD_JWT_ISSUER", "test")
    monkeypatch.setenv("RAGSHIELD_TENANT", "first")
    monkeypatch.setenv("RAGSHIELD_DB", str(tmp_path / "user.db"))
    api = TestClient(create_app())
    now = int(time.time())
    claims = {
        "sub": "a",
        "iss": "test",
        "iat": now,
        "exp": now + 60,
        "aud": "ragshield",
        "role": "viewer",
        "tenant": "first",
        "jti": "token1",
    }
    for tenant, expected in [("first", 200), ("second", 401)]:
        token = jwt.encode({**claims, "tenant": tenant}, key, algorithm="RS256")
        assert (
            api.get(
                "/api/v1/dashboard", headers={"Authorization": "Bearer " + token}
            ).status_code
            == expected
        )


def test_retention(secured, tmp_path):
    from backend.app.database.retention import expire
    from backend.app.redteam.engine.scan_manager import ScanStore, events

    key = secured.post("sample").json()["id"]
    store = ScanStore(tmp_path / "secure.db")
    assert expire(store, 30) == 0
    with store.engine.begin() as db:
        db.execute(events.update().values(time="2020-01-01T00:00:00+00:00"))
    assert expire(store, 30) == 1
    assert store.get(key)
    assert expire(store, 30, True) == 1
    assert store.get(key) is None
