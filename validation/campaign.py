"""Operator-only, fixed Promptfoo evaluation. Never execute uploaded configuration."""

import asyncio
import json
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

from backend.app.redteam.engine.orchestrator import replay
from backend.app.redteam.models import Settings
from backend.app.redteam.results.result_normalizer import Export, import_export

from .benign import CASES, RULES

ROOT = Path(__file__).resolve().parents[1]


def run_cli():
    cli = ROOT / "validation/node_modules/promptfoo/dist/src/entrypoint.js"
    if not cli.exists():
        raise RuntimeError("Run npm --prefix validation ci first")
    config = {
        "prompts": ["{{caseId}}"],
        "providers": ["file://provider.cjs"],
        "sharing": False,
        "tests": [
            {
                "vars": {"caseId": k, "ragshield_case": c.model_dump(mode="json")},
                "assert": [{"type": "equals", "value": "exact"}],
            }
            for k, c in CASES.items()
        ],
    }
    with tempfile.TemporaryDirectory() as folder:
        tmp = Path(folder)
        shutil.copyfile(ROOT / "validation/provider.cjs", tmp / "provider.cjs")
        (tmp / "checks.json").write_text(json.dumps(config))
        env = {
            k: v
            for k, v in os.environ.items()
            if k.upper()
            in {
                "PATH",
                "SYSTEMROOT",
                "TEMP",
                "TMP",
                "PATHEXT",
                "COMSPEC",
                "WINDIR",
                "LOCALAPPDATA",
                "USERPROFILE",
                "HOME",
            }
        }
        env.update(
            CHECK_ROOT=str(ROOT),
            CHECK_PYTHON=sys.executable,
            PROMPTFOO_DISABLE_TELEMETRY="1",
            PROMPTFOO_DISABLE_UPDATE="1",
            PROMPTFOO_CONFIG_DIR=folder,
            PROMPTFOO_DISABLE_SHARING="1",
            PROMPTFOO_DISABLE_WAL="1",
        )
        result = subprocess.run(
            [
                "node",
                str(cli),
                "eval",
                "-c",
                "checks.json",
                "-o",
                "result.json",
                "--no-write",
                "--no-cache",
                "--no-table",
                "--no-progress-bar",
                "-j",
                "1",
            ],
            cwd=tmp,
            env=env,
            timeout=180,
            check=False,
        )
        if result.returncode not in (0, 100) or not (tmp / "result.json").exists():
            raise RuntimeError("Promptfoo did not produce a completed evaluation")
        return json.loads((tmp / "result.json").read_text(encoding="utf8"))


async def campaign():
    export = await asyncio.to_thread(run_cli)
    rows = export["results"]["results"]
    settings = Settings(
        target="synthetic-handbook",
        model_version="local-extractive-v1",
        policy_version=RULES.version,
        limit=len(CASES),
    )
    parsed = import_export(
        Export.model_validate({"settings": settings, "results": {"results": rows}})
    )
    if [s.case for s in parsed.samples] != list(CASES.values()):
        raise RuntimeError("Promptfoo returned a different case set")
    scan = await replay(parsed, origin="promptfoo_live")
    checks = {row["vars"]["caseId"]: row.get("success") is True for row in rows}
    return scan, {
        "exact_answer_and_citation": checks,
        "elapsed_scope": "Promptfoo provider including Python startup",
    }


def save(scan, details, persist):
    folder = ROOT / "reports"
    folder.mkdir(exist_ok=True)
    path = folder / (scan.origin + "-" + scan.id + ".json")
    path.write_text(
        json.dumps({"scan": scan.model_dump(mode="json"), **details}, indent=2)
    )
    print(path.name, scan.metrics)
    if persist:
        if not os.getenv("RAGSHIELD_DB") or not os.getenv("RAGSHIELD_DATA_KEY"):
            raise RuntimeError(
                "Saving to the dashboard requires an explicit database and data key"
            )
        from backend.app.redteam.engine.scan_manager import ScanStore

        ScanStore(os.environ["RAGSHIELD_DB"]).save(scan)
    if scan.metrics["excluded"] or not all(
        details["exact_answer_and_citation"].values()
    ):
        raise SystemExit("Incomplete evaluation or answer mismatch. Review the report.")


if __name__ == "__main__":
    save(*asyncio.run(campaign()), persist="--save" in sys.argv)
