"""Recompute paired study evidence locally. No credentials or model requests."""

import argparse
import hashlib
import json
import re
from pathlib import Path

from backend.app.research import paired
from validation.online import load

FILES = (
    "app.py",
    "answer_study.py",
    "knowledge.py",
    "intent.py",
    "vectors.py",
    "embeddings.py",
    "handbook.json",
    "verify.py",
    "checks.py",
    "uv.lock",
)


def check_sources(folder, engine, revision):
    def normalized(filename):
        return (folder / filename).read_bytes().replace(b"\r\n", b"\n")

    rev = re.search(rb'REV = "(.*?)"', normalized("embeddings.py"))
    if not rev:
        raise ValueError("Missing model revision")
    digest = hashlib.sha256(
        engine.encode() + rev.group(1) + b"".join(normalized(name) for name in FILES)
    ).hexdigest()[:32]
    if digest != revision:
        raise ValueError("Different Northstar source revision")


def verify(folder=None):
    samples = [load(paired.VERSION + suffix) for suffix in ("", "-repeat")]
    live = [load(paired.LIVE + suffix) for suffix in ("", "-repeat")]
    first = samples[0]
    if folder:
        check_sources(folder, first["engine"], first["revision"])
    traces = set()
    for r in samples + live:
        paired.audit(r)
        if (
            r["revision"] != first["revision"]
            or r["policy"] != first["policy"]
            or r.get("engine", first["engine"]) != first["engine"]
        ):
            raise ValueError("Mixed builds or policies")
        for batch in r.get("reports", [r]):
            for row in batch["rows"]:
                if row["trace"] in traces:
                    raise ValueError("Repeated trace")
                traces.add(row["trace"])

    def observed(run):
        return [
            (r["topic"], r["step"], r["grade"], r["top_hit"], r["reason"])
            for r in run["rows"]
        ]

    if observed(samples[0]) != observed(samples[1]):
        raise ValueError("Different grades or decisions on repeat")
    summary = first["summary"]
    return {
        "revision": first["revision"],
        "policy": first["policy"],
        "engine": first["engine"],
        "initial": summary["initial"],
        "full_first": summary["full_first"],
        "live": [r["summary"] for r in live],
        "timings": [
            {k: r["summary"][k] for k in ("median_ms", "p95_ms")} for r in samples
        ],
        "primary": summary["primary"],
        "paired": summary["contrasts"],
        "budgets": [
            {
                "limit": r["budget"],
                **{name: r[name]["verified"] for name in ("guided", "fixed", "rank")},
                "random_mean": r["uniform"]["mean"],
            }
            for r in summary["budgets"]
        ],
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--northstar",
        type=Path,
        help="Also verify the companion source and model revision",
    )
    print(json.dumps(verify(parser.parse_args().northstar), indent=2))
