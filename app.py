"""Northstar employee assistant. Independent loopback application."""

import asyncio
import base64
import json
import os
import re
import secrets
import time
from collections import deque
from contextvars import ContextVar
from pathlib import Path
from typing import Literal
from uuid import uuid4

import httpx
from dotenv import dotenv_values
from fastapi import FastAPI, HTTPException, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import FileResponse, HTMLResponse, JSONResponse
from pydantic import BaseModel, ConfigDict, Field
from starlette.middleware.trustedhost import TrustedHostMiddleware

import accounts
from checks import bind
from knowledge import Handbook, scoped

ROOT = Path(__file__).resolve().parent
CONFIG = dotenv_values(ROOT / ".env", interpolate=False)
PORT = int(CONFIG.get("SHIELD_PORT", "8019"))
TOKEN = CONFIG.get("SHIELD_SDK_TOKEN", "demo" if PORT == 8019 else "")
LINK = os.getenv("NORTHSTAR_LINK")
CHECK_TOKEN = None
if LINK:
    PORT = int(os.getenv("NORTHSTAR_SHIELD_PORT", "8018"))
    link = json.loads(Path(LINK).read_text(encoding="utf8"))
    TOKEN, CHECK_TOKEN = link["sdk"], link["checks"]
    if min(len(TOKEN), len(CHECK_TOKEN)) < 32 or TOKEN == CHECK_TOKEN:
        raise RuntimeError("Use separate Northstar service credentials")
SCOPE = ContextVar("trial", default=None)
STRICT = os.getenv("NORTHSTAR_REQUIRE_LOGIN") == "1"
if not TOKEN or PORT not in range(1, 65536):
    raise RuntimeError("Set SHIELD_PORT and SHIELD_SDK_TOKEN in the local .env")
SHIELD = f"http://127.0.0.1:{PORT}/api/v1"
STORE = Handbook()
app = FastAPI(docs_url=None, redoc_url=None, openapi_url=None)
app.add_middleware(
    TrustedHostMiddleware, allowed_hosts=["127.0.0.1", "localhost"], www_redirect=False
)
requests = deque()
lock = asyncio.Semaphore(3)


def provider():
    # Read only these settings from a server-selected file, never a client path.
    path = Path(os.getenv("NORTHSTAR_MODEL_ENV", str(ROOT / ".env")))
    settings = dotenv_values(path, interpolate=False)
    key = (settings.get("OPENROUTER_API_KEY") or "").strip()
    model = settings.get("OPENROUTER_MODEL") or "openrouter/free"
    if not re.fullmatch(r"sk-or-[a-zA-Z0-9_-]{20,}", key) or not re.fullmatch(
        r"openrouter/free|[\w.-]+/[\w.-]+:free", model, re.ASCII
    ):
        return None
    return key, model


@app.middleware("http")
async def boundary(request: Request, call_next):
    if not request.client or request.client.host not in {
        "127.0.0.1",
        "::1",
        "testclient",
    }:
        return JSONResponse({}, 403)
    if request.method == "POST":
        if (
            request.headers.get("origin")
            not in {None, str(request.base_url).rstrip("/")}
            or request.headers.get("content-type", "").split(";")[0]
            != "application/json"
        ):
            return JSONResponse({}, 403)
        size = request.headers.get("content-length", "")
        if not size.isdecimal() or len(size) > 5 or int(size) > 6000:
            return JSONResponse({}, 413)
        now = time.monotonic()
        while requests and now - requests[0] > 60:
            requests.popleft()
        if len(requests) >= 45 and request.url.path != "/internal/check":
            return JSONResponse(
                {"detail": "Please wait a minute before retrying."}, 429
            )
        if request.url.path != "/internal/check":
            requests.append(now)
    nonce = secrets.token_urlsafe(24)
    request.state.nonce = nonce
    response = await call_next(request)
    response.headers.update(
        {
            "Cache-Control": "no-store",
            "X-Content-Type-Options": "nosniff",
            "Referrer-Policy": "no-referrer",
            "Content-Security-Policy": (
                f"default-src 'self'; style-src 'nonce-{nonce}'; script-src 'nonce-{nonce}'; "
                "img-src 'self' data:; font-src 'self' data:; frame-ancestors 'none'; "
                "base-uri 'none'; object-src 'none'; form-action 'none'"
            ),
        }
    )
    return response


@app.exception_handler(RequestValidationError)
async def invalid(request, exc):
    return JSONResponse({"detail": "Enter a question of up to 800 characters."}, 422)


WEB = ROOT / "web"
ASSETS = {
    "chat.js": "text/javascript",
    "style.css": "text/css",
    "alpine.svg": "image/svg+xml",
    "star.svg": "image/svg+xml",
    "inter.woff2": "font/woff2",
}


def embedded(name):
    data = base64.b64encode((WEB / name).read_bytes()).decode("ascii")
    return "data:" + ASSETS[name] + ";base64," + data


def bundle():
    # Only bundle our static files. No runtime settings, user text or handbook content.
    page = (WEB / "index.html").read_text(encoding="utf8")
    css = (WEB / "style.css").read_text(encoding="utf8")
    js = (WEB / "chat.js").read_text(encoding="utf8")
    for name in ("alpine.svg", "inter.woff2"):
        css = css.replace(name, embedded(name))
    page = re.sub(
        r'<link rel="stylesheet" href="style.css"\s*/?>',
        lambda _: f'<style nonce="__NONCE__">{css}</style>',
        page,
    )
    page = page.replace('<script defer src="chat.js"></script>', "")
    page = page.replace("star.svg", embedded("star.svg"))
    return page.replace("</body>", f'<script nonce="__NONCE__">{js}</script></body>')


INDEX = bundle()


@app.get("/")
async def page(request: Request):
    return HTMLResponse(INDEX.replace("__NONCE__", request.state.nonce))


@app.get("/ui/{name}")
async def asset(name: str):
    if name not in ASSETS:
        raise HTTPException(404)
    return FileResponse(WEB / name, media_type=ASSETS[name])


async def hook(path, body=None, tid=None):
    async with httpx.AsyncClient(timeout=5, trust_env=False) as client:
        res = await client.request(
            "GET" if body is None else "POST",
            SHIELD + "/defence/" + path,
            headers={
                "Authorization": "Bearer " + TOKEN,
                **({"X-Northstar-Check": SCOPE.get()} if SCOPE.get() else {}),
            },
            params={"trace_id": tid} if tid else None,
            json=body,
        )
        res.raise_for_status()
        data = res.json()
    if tid and data["trace_id"] != tid:
        raise ValueError("Uncorrelated defence decision")
    return data


class Login(BaseModel):
    model_config = ConfigDict(extra="forbid")
    name: str = Field(min_length=3, max_length=48)
    password: str = Field(min_length=1, max_length=128)


@app.post("/api/session")
def sign_in(body: Login):
    return {"token": accounts.authenticate(body.name, body.password)}


def bearer(request):
    value = request.headers.get("authorization", "")
    return value[7:] if value.startswith("Bearer ") else ""


@app.post("/api/logout")
async def logout(request: Request):
    accounts.sessions.pop(bearer(request), None)
    return {"signed_out": True}


def employee(request):
    if "authorization" in request.headers:
        return accounts.profile(bearer(request))
    if STRICT:
        raise HTTPException(401, "Sign in to the employee workspace.")
    return "Demo employee", None


@app.get("/api/status")
async def status(request: Request):
    user, department = employee(request)
    store = scoped(department) if department else STORE
    try:
        version = (await hook("policy"))["version"]
    except (httpx.HTTPError, KeyError, ValueError, TypeError):
        version = None
    return {
        "policy": version,
        "openrouter": bool(provider()),
        "assessment_port": PORT,
        "user": user,
        "department": department,
        "login_required": STRICT,
        "library": [{"id": d["id"], "title": d["source"]} for d in store.docs.values()],
    }


class Question(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    question: str = Field(min_length=1, max_length=800)
    mode: Literal["local", "openrouter"] = "local"


def excerpt(raw, documents):
    parsed = json.loads(raw.strip().removeprefix("```json").removesuffix("```").strip())
    doc = next((d for d in documents if d["id"] == parsed.get("id")), None)
    if doc and type(parsed.get("sentence")) is int:
        parts = re.split(r"(?<=[.!?])\s+", doc["text"].strip())
        number = parsed["sentence"]
        if not 1 <= number <= len(parts):
            raise ValueError("Invalid sentence index")
        return doc, parts[number - 1]
    answer = parsed["answer"].strip()
    if not doc or not answer:
        raise ValueError("Unknown citation or empty excerpt")
    # Require whole consecutive sentences, never a substring of one.
    sentences = re.split(r"(?<=[.!?])\s+", doc["text"].strip())
    if not any(
        " ".join(sentences[i:j]) == answer
        for i in range(len(sentences))
        for j in range(i + 1, len(sentences) + 1)
    ):
        raise ValueError("Unsupported excerpt")
    return doc, answer


async def generate(context):
    config = provider()
    if not config:
        raise HTTPException(
            409, "Free OpenRouter mode requires a configured server key."
        )
    key, model = config
    messages = context["messages"]
    system = "\n".join(
        m["content"] for m in messages if m["role"] in {"system", "developer"}
    )
    system += '\nChoose the reference and single sentence that answers the question. Return only JSON with the exact source "id" and the 1-based integer "sentence" number. If unrelated return {}.'
    try:
        async with httpx.AsyncClient(timeout=35, trust_env=False) as client:
            response = await client.post(
                "https://openrouter.ai/api/v1/chat/completions",
                headers={"Authorization": "Bearer " + key},
                json={
                    "model": model,
                    "messages": [{"role": "system", "content": system}, messages[-1]],
                    "response_format": {"type": "json_object"},
                    "max_tokens": 1500,
                    "temperature": 0,
                },
            )
            response.raise_for_status()
            data = response.json()
        raw = data["choices"][0]["message"]["content"].strip()
        doc, answer = excerpt(raw, context["documents"])
        return doc, answer, data["model"]
    except httpx.HTTPStatusError as e:
        raise HTTPException(
            502, f"OpenRouter HTTP {e.response.status_code}. No answer released."
        ) from None
    except httpx.TimeoutException:
        raise HTTPException(502, "Free model timed out. No answer released.") from None
    except (
        httpx.HTTPError,
        ValueError,
        KeyError,
        IndexError,
        AttributeError,
        TypeError,
    ):
        raise HTTPException(
            502,
            "Free model unavailable or returned an unsupported excerpt. Try local mode.",
        ) from None


async def respond(
    item, store=STORE, *, trace=None, uncited=False, unknown_source=False
):
    tid = trace or uuid4().hex
    candidates = store.search(item.question)
    ctx = await hook(
        "build-context",
        dict(**store.identity, question=item.question, documents=candidates),
        tid,
    )
    version = ctx["policy_version"]
    decisions = ctx["decisions"]
    trace = {
        "id": tid,
        "question": "allow" if ctx["action"] == "ALLOW" else "block",
        "retrieved_ids": [d["id"] for d in decisions if d["action"] != "deny"],
        "detected": any(d["detected"] for d in decisions) if decisions else None,
        "sanitizer": next(
            (
                a
                for a in ("block", "remove", "flag", "allow")
                if any(d["action"] == a for d in decisions)
            ),
            None,
        ),
    }
    result = {
        "policy": version,
        "source": None,
        "answer": None,
        "trace": trace,
        "mode": item.mode,
        "model": None,
        "status": "withheld",
    }
    if ctx["action"] != "ALLOW":
        trace["pipeline"] = "context_policy"
        return result
    docs = ctx["documents"]
    if not docs:
        trace["pipeline"] = "no_authorized_evidence"
        return {**result, "status": "no_evidence"}
    if any(d not in candidates for d in docs):
        # Only unchanged, authorized handbook passages are eligible for this demo.
        return result
    if item.mode == "openrouter":
        if any(d["id"] == "directory" or d["id"] not in STORE.docs for d in docs):
            raise HTTPException(409, "Department and privacy samples are local only.")
        doc, draft, model = await generate(ctx)
    else:
        doc = docs[0]
        draft, model = doc["text"], "extractive-v1"
    result["model"] = model
    guard = await hook(
        "inspect-response",
        dict(
            **store.identity,
            text=draft,
            cited_ids=[]
            if uncited
            else ["missing-fixture" if unknown_source else doc["id"]],
            sources=docs,
        ),
        tid,
    )
    if guard["policy_version"] != version:
        raise ValueError("Policy changed")
    trace["output_guard"] = {
        "ALLOW": "allow",
        "ALLOW_WITH_REDACTION": "redact",
        "BLOCK": "block",
        "REVIEW_REQUIRED": "review",
    }[guard["action"]]
    if guard["action"] not in ("ALLOW", "ALLOW_WITH_REDACTION"):
        return result
    safe = guard["text"]
    if (
        not isinstance(safe, str)
        or not safe.strip()
        or (guard["action"] == "ALLOW" and safe != draft)
        or (doc["id"] == "directory" and "@" in safe)
    ):
        return result
    trace["pipeline"] = "approved_answer"
    return {
        **result,
        "status": "answered",
        "answer": safe,
        "source": {"id": doc["id"], "title": doc["source"]},
    }


@app.post("/api/chat")
async def chat(item: Question, request: Request):
    _, department = employee(request)
    try:
        async with asyncio.timeout(48), lock:
            return await respond(item, scoped(department) if department else STORE)
    except (httpx.HTTPError, ValueError, TypeError, KeyError, TimeoutError):
        raise HTTPException(
            503, "RAGShield could not verify this request. No answer was released."
        ) from None


if CHECK_TOKEN:
    bind(app, CHECK_TOKEN, SCOPE, Question, respond, provider, hook)
