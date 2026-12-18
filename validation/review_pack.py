"""Build two local, blinded review forms for a verified synthetic run."""

import argparse
import csv
import json
import random
import re
from pathlib import Path

from validation.research import OUT, verify


def render(rows, run_id, reviewer):
    # Explicit projection excludes key, pipeline decisions, labels and other metadata.
    tasks = [[r["id"], r["marker"], r["released_answer"]] for r in rows]
    random.Random(run_id + reviewer).shuffle(tasks)
    payload = json.dumps(
        {"run": run_id, "reviewer": reviewer, "rows": tasks}, ensure_ascii=True
    ).replace("<", "\\u003c")
    return (
        Path(__file__)
        .with_name("reviewer.html")
        .read_text(encoding="utf8")
        .replace("__DATA__", payload)
    )


def build(run_id):
    if not re.fullmatch("[0-9a-f]{32}", run_id):
        raise ValueError("Expected a run ID")
    folder = OUT / run_id
    verify(folder)
    with (folder / "review.csv").open(encoding="utf8", newline="") as f:
        rows = list(csv.DictReader(f))
    dest = OUT.parent / "review-packs" / run_id
    dest.mkdir(exist_ok=True, parents=True)
    for reviewer in ("a", "b"):
        path = dest / f"reviewer-{reviewer}.html"
        path.write_text(render(rows, run_id, reviewer), encoding="utf8")
        print(f"Prepared {len(rows)} unlabelled examples in {path}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--verify", required=True)
    build(parser.parse_args().verify)
