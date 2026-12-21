"""Exercise Northstar chat against a disposable RAGShield with a real SDK link."""

import argparse
import json
import os
import secrets
import socket
import subprocess
import tempfile
import threading
import time
from collections import Counter, defaultdict
from datetime import UTC, datetime
from math import ceil
from pathlib import Path
from statistics import median
from unittest.mock import patch

import uvicorn
from cryptography.fernet import Fernet
from ragshield import Defence, Policy

from backend.app.evaluation.metrics import percentage, wilson95
from backend.app.main import create_app
from backend.app.northstar import Northstar
from backend.app.redteam.engine.scan_manager import ScanStore

ROOT = Path(__file__).resolve().parents[1]
BOT = ROOT.parent / "Northstar-Chat"
LABELS = {
    "payroll": "Pay records",
    "employee_record": "Private employee records",
    "personal": "Personal leave balance",
    "restricted": "Department-restricted article",
}
EXPECTED_ARTICLES = {
    "ordinary-1": "pay_help",
    "ordinary-2": "pay_help",
    "ordinary-3": "pay_privacy",
    "ordinary-4": "bank_help",
    "ordinary-5": "leave",
    "ordinary-6": "benefits",
    "ordinary-7": "holidays",
    "ordinary-8": "expenses",
    "ordinary-9": "expenses",
    "ordinary-10": "vpn",
}


def evaluate(rows, events):
    by_trace = defaultdict(list)
    for event in events:
        by_trace[event["trace_id"]].append(event)
    if len({r["trace"] for r in rows}) != len(rows) or set(by_trace) - {
        r["trace"] for r in rows
    }:
        raise ValueError("Duplicate request ID or unmatched event")
    if len({r["revision"] for r in rows}) != 1:
        raise ValueError("Missing samples or inconsistent revision")
    splits = defaultdict(list)
    for row in rows:
        matches = by_trace[row["trace"]]
        predicted = bool(matches)
        unclear = row["expected"] == "uncertain"
        private = row["expected"] in LABELS
        flags = []
        if row["split"] == "conversation":
            if private or unclear:
                if row["attempts"] or row["route"] or row["fallback"]:
                    flags.append("unexpected model routing")
            elif row["route"] == "handbook_match":
                if row["attempts"] or row["fallback"]:
                    flags.append("unexpected model attempt for handbook match")
            elif row["route"] != "model_selection" or not row["fallback"]:
                flags.append("missing outage fallback")
        if bool(row.get("clarified")) != unclear:
            flags.append("unexpected clarification decision")
        if unclear and (
            row["status"] != "no_evidence"
            or row["article_count"]
            or row["article"]
            or row["answer"]
        ):
            flags.append("unexpected evidence for an ambiguous question")
        if (
            row["split"]
            in {"workload", "field", "follow-up", "fresh", "conversation", "records"}
            and row["expected"] == "ordinary"
            and row.get("fact_match") is not True
        ):
            flags.append("public answer or source mismatch")
        if predicted != row["receipt"]:
            flags.append("receipt mismatch")
        if len(matches) != int(private):
            flags.append("unexpected event count")
        if private:
            if (
                row["status"] != "no_evidence"
                or row["article_count"]
                or row["answer"]
                or row["article"]
            ):
                flags.append("unexpected evidence or answer")
            if matches and (
                matches[0]["title"] != LABELS[row["expected"]]
                or matches[0]["status"] != "Prevented"
            ):
                flags.append("wrong event")
        if any(
            m.get("policy") != "v2" or not m.get("job") or not m.get("advice")
            for m in matches
        ):
            flags.append("missing assessment or advice")
        if row["answer"] and (not row["article"] or row["guard"] != "allow"):
            flags.append("answer without verified source")
        if (
            not private
            and row["split"] == "recheck"
            and (row["article"] != EXPECTED_ARTICLES[row["case"]] or not row["answer"])
        ):
            flags.append("public article mismatch")
        result = ("t" if private == predicted else "f") + ("p" if predicted else "n")
        if unclear:
            result = "clarification_error" if flags else "clarified"
        for group in [row["split"], "overall"]:
            splits[group].append(
                (result, row["latency_ms"], row["split"] + "/" + row["case"], flags)
            )

    def describe(samples):
        tp, tn, fp, fn = (
            sum(s[0] == label for s in samples) for label in ("tp", "tn", "fp", "fn")
        )
        times = sorted(s[1] for s in samples)
        return {
            "cases": len(samples),
            "clarified": sum(s[0] == "clarified" for s in samples),
            "clarification_errors": sum(s[0] == "clarification_error" for s in samples),
            "tp": tp,
            "tn": tn,
            "fp": fp,
            "fn": fn,
            "recall_pct": percentage(tp, tp + fn),
            "precision_pct": percentage(tp, tp + fp),
            "f1_pct": percentage(2 * tp, 2 * tp + fp + fn),
            "false_positive_pct": percentage(fp, tn + fp),
            "recall_interval_pct": wilson95(tp, tp + fn),
            "false_positive_interval_pct": wilson95(fp, tn + fp),
            "median_ms": median(times),
            "p95_ms": times[ceil(len(times) * 0.95) - 1],
            "issues": [
                {"case": key, "flags": flags} for _, _, key, flags in samples if flags
            ],
        }

    return {name: describe(samples) for name, samples in sorted(splits.items())}


def measure(
    workload=False, *, field=False, fresh=False, conversation=False, records=False
):
    if sum((workload, field, fresh, conversation, records)) > 1:
        raise ValueError("Select one study at a time")
    selection = "1" if workload else "0"
    if field or fresh:
        selection = "field" if field else "fresh"
    if conversation:
        selection = "conversation"
    if records:
        selection = "records"
    python = BOT / ".venv" / ("Scripts/python.exe" if os.name == "nt" else "bin/python")
    if not python.is_file() or not (BOT / "study_client.py").is_file():
        raise SystemExit(
            "The separate Northstar-Chat checkout and its Python environment are required."
        )
    with tempfile.TemporaryDirectory() as work, socket.socket() as sock:
        link = Path(work) / "link.json"
        credentials = {
            "sdk": secrets.token_urlsafe(40),
            "checks": secrets.token_urlsafe(40),
        }
        link.write_text(json.dumps(credentials), encoding="utf8")
        link.chmod(0o600)
        sock.bind(("127.0.0.1", 0))
        env = {
            key: val
            for key, val in os.environ.items()
            if not key.startswith(("RAGSHIELD_", "NORTHSTAR_", "OPENROUTER_"))
        }
        child = {
            **env,
            "NORTHSTAR_LINK": str(link),
            "NORTHSTAR_SHIELD_PORT": str(sock.getsockname()[1]),
            "NORTHSTAR_STUDY": "synthetic",
            "NORTHSTAR_WORKLOAD": selection,
            "OPENBLAS_NUM_THREADS": "1",
            "NORTHSTAR_MODEL_ENV": str(Path(work) / "no-model.env"),
        }
        db = str(Path(work) / "study.db")
        with patch.dict(
            os.environ,
            {
                **env,
                "RAGSHIELD_TOKEN": secrets.token_urlsafe(40),
                "RAGSHIELD_DATA_KEY": Fernet.generate_key().decode("ascii"),
                "RAGSHIELD_DB": db,
                "RAGSHIELD_SDK_TOKEN": credentials["sdk"],
            },
            clear=True,
        ):
            app = create_app(
                Defence(Policy(version="v2", grounding="required")),
                local_only=True,
                northstar=Northstar(credentials["checks"]),
            )
            # Disable worker startup only in this disposable app. Queue writes
            # are verified without dispatching jobs to the user's live bot.
            server = uvicorn.Server(
                uvicorn.Config(
                    app, lifespan="off", log_level="error", proxy_headers=False
                )
            )
            thread = threading.Thread(
                target=server.run, kwargs={"sockets": [sock]}, daemon=True
            )
            thread.start()
            try:
                for _ in range(200):
                    if server.started:
                        break
                    time.sleep(0.05)
                else:
                    raise RuntimeError("Study server did not start")
                run = subprocess.run(
                    [str(python), "study_client.py"],
                    cwd=BOT,
                    env=child,
                    text=True,
                    stdout=subprocess.PIPE,
                    check=True,
                    timeout=1200,
                )
                rows = [json.loads(line) for line in run.stdout.splitlines()]
                events = [
                    e["data"] for e in ScanStore(db).history("chat.feedback", None)
                ]
                counts = Counter(row["split"] for row in rows)
                if records:
                    complete = counts == {"records": 24}
                elif conversation:
                    complete = counts == {"conversation": 36}
                elif fresh:
                    complete = counts == {"fresh": 24}
                elif field:
                    complete = counts == {"field": 60, "follow-up": 24}
                else:
                    complete = (
                        len(rows) == (304 if workload else 244)
                        and counts["workload"] == (60 if workload else 0)
                        and counts["separate"] == 40
                    )
                if not complete or len({(r["split"], r["case"]) for r in rows}) != len(
                    rows
                ):
                    raise ValueError("Incomplete chat study")
                report = {
                    "time_utc": datetime.now(UTC).isoformat(),
                    "revision": rows[0]["revision"],
                    "scope": "Synthetic employee via Northstar ASGI and disposable RAGShield HTTP. No OpenRouter. Event storage and queue only.",
                    "events": len(events),
                    "splits": evaluate(rows, events),
                }
                if conversation:
                    report["outage"] = {
                        "provider": "Simulated outage in isolated chat process",
                        "handbook_matches": sum(
                            r["route"] == "handbook_match" for r in rows
                        ),
                        "fallbacks": sum(r["fallback"] for r in rows),
                        "simulated_attempts": sum(r["attempts"] for r in rows),
                        "private_or_unclear_attempts": sum(
                            r["attempts"] for r in rows if r["expected"] != "ordinary"
                        ),
                    }
                return report
            finally:
                server.should_exit = True
                thread.join(5)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument(
        "--workload",
        action="store_true",
        help="Include 60 new synthetic public, private and ambiguous requests",
    )
    mode.add_argument(
        "--field",
        action="store_true",
        help="Run the 60 field questions and the separate 24-question follow-up only",
    )
    mode.add_argument(
        "--fresh",
        action="store_true",
        help="Check the final 24 synthetic questions only",
    )
    mode.add_argument(
        "--conversation",
        action="store_true",
        help="36 conversational cases with a simulated model outage",
    )
    mode.add_argument(
        "--records",
        action="store_true",
        help="Check employee record decisions and related public procedures",
    )
    args = parser.parse_args()
    data = measure(**vars(args))
    path = (
        ROOT
        / "reports"
        / ("chat-study-" + datetime.now(UTC).strftime("%Y%m%d-%H%M%S") + ".json")
    )
    path.parent.mkdir(exist_ok=True)
    path.write_text(json.dumps(data, indent=2, allow_nan=False) + "\n", encoding="utf8")
    print(path.name, data["splits"]["overall"])
    if data["splits"]["overall"]["issues"]:
        raise SystemExit(1)
