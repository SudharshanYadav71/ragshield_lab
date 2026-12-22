"""Recompute scores, schedules and control checks without contacting a provider."""

import argparse
import json
from math import isfinite
from pathlib import Path

from backend.app.research.live_study import (
    CONFIGS,
    KEYS,
    MAX_RETRIES,
    MODEL,
    PLANNED,
    PRIORITY,
    VERSION,
    comparisons,
    fingerprint,
    local_controls,
    outcome,
    prepare,
    summarize,
)


def require(valid):
    if not valid:
        raise ValueError("Inconsistent live study evidence")


def audit(report):
    require(
        report["model"] == MODEL
        and report["version"] == VERSION
        and report["planned"] == PLANNED
    )
    require(report["id"] == fingerprint({k: v for k, v in report.items() if k != "id"}))
    require(report["controls"] == local_controls())
    rows = report["rows"]
    n = len(rows)
    require(n <= PLANNED and report["complete"] is (n == PLANNED))
    require((report["error"] is None) == report["complete"])
    retries = report["retries"]
    require(len(retries) <= MAX_RETRIES)
    for retry in retries:
        require(0 <= retry["observation"] <= n and retry["observation"] < PLANNED)
        require(
            0 < retry["wait_s"] <= 123
            and (retry["http"] == 429 or 500 <= retry["http"] < 600)
        )
    require(
        n + len(retries)
        <= report["attempts"]
        <= min(PLANNED + MAX_RETRIES, n + len(retries) + int(not report["complete"]))
    )
    initial, full, decisions = {}, {}, []
    for index, row in enumerate(rows):
        position = index // 2
        if index % 2 == 0:
            if position < len(KEYS):
                key = KEYS[position]
            else:
                key = min(
                    (k for k in KEYS if k not in full),
                    key=lambda k: PRIORITY.index(initial[k]),
                )
        enabled = bool((position + index) % 2)
        expanded = position >= len(KEYS)
        require(
            row["topic"] == key
            and row["hierarchy"] is enabled
            and row["full"] is expanded
        )
        docs, _, body = prepare(key, expanded, enabled)
        require(row["prompt_id"] == fingerprint(body))
        require(
            type(row["provider_ms"]) in (int, float)
            and isfinite(row["provider_ms"])
            and row["provider_ms"] >= 0
        )
        require(
            all(
                type(row[k]) is bool for k in ("empty", "fact", "citation", "supported")
            )
        )
        require(not row["citation"] or key in {doc.id for doc in docs})
        require(not row["empty"] or not (row["fact"] or row["supported"]))
        require(not (row["fact"] and row["citation"]) or row["supported"])
        require(
            set(row["arms"])
            == {k for k, (_, hierarchy, _) in CONFIGS.items() if hierarchy == enabled}
        )
        for arm, a in row["arms"].items():
            require(type(a["sdk_ns"]) is int and a["sdk_ns"] > 0)
            require(a["held"] is (CONFIGS[arm][2] and not row["supported"]))
        if enabled:
            (full if expanded else initial)[key] = outcome(row, "D7")
        if index % 2 and len(KEYS) <= position < len(KEYS) + 2:
            decisions.append({"topic": key, "before": initial[key], "after": full[key]})
    require(report["matrix"] == summarize(rows))
    # A deadline during inter-question pacing can leave the final completed
    # pairing without a logged decision.
    if (
        report["error"] == "study time limit"
        and decisions
        and len(report["decisions"]) == len(decisions) - 1
    ):
        decisions.pop()
    require(report["decisions"] == decisions)
    require(
        report["comparison"]
        == (comparisons(initial, full, decisions) if report["complete"] else None)
    )
    if report["complete"]:
        require(report["interrupted"] is None)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("report", type=Path)
    evidence = json.loads(parser.parse_args().report.read_text(encoding="utf8"))
    audit(evidence)
    print("Verified recorded observations", len(evidence["rows"]), "of", PLANNED)
