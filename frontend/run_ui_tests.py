"""Run React integration tests against a disposable, loopback-only app."""

import os
import socket
import subprocess
import sys
import threading
import time
from pathlib import Path

import uvicorn

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from backend.app.demo import app

with socket.socket() as sock:
    sock.bind(("127.0.0.1", 0))
    address = f"http://127.0.0.1:{sock.getsockname()[1]}"
    server = uvicorn.Server(uvicorn.Config(app, log_level="error"))
    thread = threading.Thread(
        target=server.run, kwargs={"sockets": [sock]}, daemon=True
    )
    # Each jsdom worker loads a separate document. Keep CI and demo laptops
    # responsive when the Northstar and API suites run on the same machine.
    workers = (
        []
        if any(a.startswith("--maxWorkers") for a in sys.argv[1:])
        else ["--maxWorkers=2"]
    )
    thread.start()
    try:
        for _ in range(200):
            if server.started:
                break
            time.sleep(0.05)
        if not server.started:
            raise RuntimeError("Local test server did not start")
        result = subprocess.run(
            [
                "node",
                "node_modules/vitest/vitest.mjs",
                "run",
                "--reporter=verbose",
                *workers,
                *sys.argv[1:],
            ],
            env={**os.environ, "TEST_API": address},
            check=False,
        )
    finally:
        server.should_exit = True
        thread.join(5)
    sys.exit(result.returncode)
