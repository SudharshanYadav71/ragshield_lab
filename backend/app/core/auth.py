import os
import re
import secrets
import time
from pathlib import Path
from typing import Annotated

import jwt
from fastapi import Depends, HTTPException, Request
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from ragshield.client import signature

from ..redteam.engine.scan_manager import actor


def permitted(role, method, path):
    """Non-admin roles only gain access to explicitly assigned operations."""
    if role == "admin":
        return True
    if role == "sdk":
        return (method == "GET" and path == "/defence/policy") or (
            method == "POST"
            and path
            in {
                "/defence/inspect-retrieved",
                "/defence/build-context",
                "/defence/inspect-response",
                "/defence/validate-tool",
            }
        )
    if method == "GET" and role in {"viewer", "auditor", "analyst"}:
        return path in {
            "/dashboard",
            "/defence/policy",
            "/redteam/scans/{scan_id}",
            "/redteam/scans/{scan_id}/results",
            "/feedback/{scan_id}",
            "/feedback/{scan_id}/analysis",
            "/metrics/{scan_id}",
            "/assessment-jobs",
            "/chat-feedback",
            "/research/sdk-coverage",
            "/research/public-verification",
            "/research/validation",
            "/research/validation/example",
            "/research/evaluations",
            "/research/evaluations/example",
            "/research/evaluations/{event_id}",
            "/reports/{scan_id}",
        }
    return (
        role == "analyst"
        and method == "POST"
        and path
        in {
            "/sample",
            "/redteam/regression",
            "/redteam/scans",
            "/redteam/suites/{name}",
            "/assessment-jobs",
            "/redteam/promptfoo",
            "/experiments/compare",
        }
    )


def authorization(token, store):
    signing = os.getenv("RAGSHIELD_SIGNING_KEY")
    if os.getenv("RAGSHIELD_PRODUCTION") == "1" and len(signing or "") < 32:
        raise RuntimeError("Configure a separate SDK signing key")
    public = os.getenv("RAGSHIELD_JWT_PUBLIC_KEY_FILE")
    key = Path(public).read_bytes() if public else None
    tenant = os.getenv("RAGSHIELD_TENANT")
    issuer = os.getenv("RAGSHIELD_JWT_ISSUER")
    if public and (not key.strip() or not issuer or not tenant):
        raise RuntimeError("JWT requires issuer and tenant")
    keys = {
        "admin": token,
        "analyst": os.getenv("RAGSHIELD_ANALYST_TOKEN"),
        "viewer": os.getenv("RAGSHIELD_VIEWER_TOKEN"),
        "auditor": os.getenv("RAGSHIELD_AUDITOR_TOKEN"),
        "sdk": os.getenv("RAGSHIELD_SDK_TOKEN"),
    }
    active = [v for v in keys.values() if v]
    if os.getenv("RAGSHIELD_PRODUCTION") == "1" and (
        not tenant or not tenant.strip() or any(len(v.strip()) < 32 for v in active)
    ):
        raise RuntimeError(
            "Set a tenant and high-entropy credentials of at least 32 characters"
        )
    if len(active) != len(set(active)):
        raise RuntimeError("Use distinct tokens for each role")
    secrets_used = active + [v for v in (signing, os.getenv("RAGSHIELD_DATA_KEY")) if v]
    if len(secrets_used) != len(set(secrets_used)):
        raise RuntimeError("Separate role credentials, signing and encryption keys")

    async def authenticate(
        request: Request,
        credentials: Annotated[HTTPAuthorizationCredentials, Depends(HTTPBearer())],
    ):
        if len(request.headers.getlist("authorization")) != 1:
            raise HTTPException(401, "Unauthorized")
        role = next(
            (
                k
                for k, v in keys.items()
                if v
                and secrets.compare_digest(credentials.credentials.encode(), v.encode())
            ),
            None,
        )
        if not role and key:
            try:
                claims = jwt.decode(
                    credentials.credentials,
                    key,
                    algorithms=["RS256"],
                    issuer=issuer,
                    audience="ragshield",
                    options={"require": ["exp", "iat", "sub", "jti", "tenant", "role"]},
                )
                if (
                    claims["tenant"] == tenant
                    and claims["role"] in keys
                    and isinstance(claims["sub"], str)
                    and claims["sub"].strip()
                    and isinstance(claims["jti"], str)
                    and claims["jti"].strip()
                    and type(claims["iat"]) is int
                    and type(claims["exp"]) is int
                    and 0 < claims["exp"] - claims["iat"] <= 900
                    and claims["jti"]
                    not in {
                        item.strip()
                        for item in os.getenv("RAGSHIELD_REVOKED_JTI", "").split(",")
                    }
                ):
                    role = claims["role"]
            except (jwt.InvalidTokenError, TypeError, ValueError, OverflowError):
                role = None
        if not role:
            raise HTTPException(401, "Unauthorized")
        path = request.scope["route"].path
        hook = path.startswith("/api/v1/defence/")
        if not permitted(role, request.method, path.removeprefix("/api/v1")):
            raise HTTPException(403, "Insufficient permissions")
        if signing and hook and request.method == "POST":
            if any(
                len(request.headers.getlist(h)) != 1
                for h in ("x-rag-time", "x-rag-nonce", "x-rag-signature")
            ):
                raise HTTPException(401, "Invalid integration request")
            stamp = request.headers.get("x-rag-time", "")
            nonce = request.headers.get("x-rag-nonce", "")
            supplied = request.headers.get("x-rag-signature", "")
            now = int(time.time())
            path_bytes = request.scope["raw_path"]
            if request.scope["query_string"]:
                path_bytes += b"?" + request.scope["query_string"]
            if not (
                re.fullmatch("[0-9]{10}", stamp)
                and abs(now - int(stamp)) <= 60
                and re.fullmatch("[a-f0-9]{32}", nonce)
                and re.fullmatch("[a-f0-9]{64}", supplied)
                and secrets.compare_digest(
                    supplied,
                    signature(signing, stamp, nonce, path_bytes, await request.body()),
                )
                and store.claim_nonce(nonce, now)
            ):
                raise HTTPException(401, "Invalid integration request")
        actor.set(role)

    return authenticate
