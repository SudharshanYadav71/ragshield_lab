"""Loopback-only disposable workspace. Never use this entry point in production."""

import os
from pathlib import Path
from tempfile import TemporaryDirectory

from cryptography.fernet import Fernet
from fastapi.testclient import TestClient
from ragshield import Policy

from .main import create_app
from .redteam.engine.scan_manager import ScanStore
from .redteam.regression import Options, evaluate

if os.environ.get("RAGSHIELD_PRODUCTION") == "1":
    raise RuntimeError("The disposable preview cannot run in production mode")
workspace = TemporaryDirectory()
for key in list(os.environ):
    if key.startswith("RAGSHIELD_"):
        del os.environ[key]
os.environ.update(RAGSHIELD_DB=workspace.name + "/demo.db", RAGSHIELD_TOKEN="demo")
os.environ["RAGSHIELD_DATA_KEY"] = Fernet.generate_key().decode()
promptfoo_check = None
if (
    Path(__file__).resolve().parents[2]
    / "validation/node_modules/promptfoo/dist/src/entrypoint.js"
).is_file():
    from validation.campaign import campaign

    promptfoo_check = campaign
app = create_app(promptfoo_check=promptfoo_check, local_only=True)
with TestClient(app, headers={"Authorization": "Bearer demo"}) as client:
    for strategy in ["fixed", "adaptive"]:
        client.post("/api/v1/sample", params={"strategy": strategy}).raise_for_status()
    for strategy in ["fixed", "adaptive"]:
        client.post(
            "/api/v1/redteam/regression", json={"strategy": strategy}
        ).raise_for_status()
    # An isolated historical policy for the disposable demonstration only.
    baseline = Policy(
        version="lab-01", sanitizer="flag", hierarchy=False, output="allow"
    )
    store = ScanStore(os.environ["RAGSHIELD_DB"])
    store.log(
        "policy.fixture",
        baseline.model_dump(
            mode="json", exclude={"tenant", "allowed_tools", "sensitive_terms"}
        ),
    )
    store.save(client.portal.call(evaluate, baseline, Options(strategy="fixed")))
