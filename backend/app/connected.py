"""Loopback workspace for the synthetic Northstar integration."""

import json
import os
import secrets
from pathlib import Path

from .core.key_store import assessment_key
from .main import create_app
from .northstar import Northstar


def create_connected():
    if os.getenv("RAGSHIELD_PRODUCTION") == "1":
        raise RuntimeError(
            "Use the managed service for production. This entry point is loopback only."
        )
    root = Path(
        os.getenv(
            "RAGSHIELD_WORKSPACE",
            Path(__file__).resolve().parents[2] / ".local" / "northstar",
        )
    )
    root.mkdir(parents=True, exist_ok=True, mode=0o700)
    link = root / "link.json"
    db = root / "assessments.db"
    if not link.exists():
        with link.open("x", encoding="utf8") as out:
            json.dump(
                {"sdk": secrets.token_urlsafe(40), "checks": secrets.token_urlsafe(40)},
                out,
            )
        link.chmod(0o600)
    keys = json.loads(link.read_text(encoding="utf8"))
    os.environ.update(
        RAGSHIELD_DB=os.getenv("NORTHSTAR_ASSESSMENT_DB", str(db)),
        RAGSHIELD_DATA_KEY=assessment_key(root).decode("ascii"),
        RAGSHIELD_TOKEN=os.environ.get("RAGSHIELD_TOKEN") or "demo",
        RAGSHIELD_SDK_TOKEN=keys["sdk"],
    )
    if keys["sdk"] == keys["checks"]:
        raise RuntimeError("Separate the service credentials.")
    return create_app(local_only=True, northstar=Northstar(keys["checks"]))
