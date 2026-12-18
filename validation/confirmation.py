"""Replay the desk study against the checked-in per-seed results and trace hashes."""

import json
from pathlib import Path

from backend.app.confirmation import DIRECTORIES, answer_study, contact_replay

ROOT = Path(__file__).resolve().parents[1]
PUBLISHED = ROOT / "docs" / "evidence-confirmation"


def collect(split):
    summary, groups, traces = answer_study(split)
    summary["contact_replay"] = contact_replay(split)
    return {"summary": summary, "runs": groups}, traces


def replay(split):
    report, traces = collect(split)
    expected = json.loads((PUBLISHED / f"{split}.json").read_text(encoding="utf8"))
    if report != expected:
        raise ValueError(f"{split} evidence differs from the published results")
    directory = ROOT / ".local" / "confirmation" / report["summary"]["digest"]
    directory.mkdir(exist_ok=True, parents=True)
    (directory / "lookups.json").write_text(
        json.dumps(traces, sort_keys=True), encoding="utf8"
    )
    print(
        f"Verified {len(traces)} lookups, per-seed results and contact replay for {split}. Evidence in {directory}"
    )


if __name__ == "__main__":
    for name in DIRECTORIES:
        replay(name)
