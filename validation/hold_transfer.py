"""Secondary comparisons against retrieval and earlier Northstar results."""

import argparse
import json
import re
from collections import Counter
from math import log, sqrt
from pathlib import Path

from backend.app.feedback import public_checks
from backend.app.feedback.hold_ranking import order
from backend.app.research import overblocking

from . import hold_protocol as protocol
from . import hold_study

SUMMARY = hold_study.ARCHIVE.with_name("paired-public-summary.json")


def retrieval(texts, incident):
    """Rank once by cosine similarity of smoothed TF-IDF vectors."""
    tokens = {k: Counter(re.findall("[a-z]+", v.lower())) for k, v in texts.items()}
    freq = Counter(w for bag in tokens.values() for w in bag)
    weights = {w: 1 + log((len(texts) + 1) / (n + 1)) for w, n in freq.items()}
    vectors = {}
    for key, counts in tokens.items():
        raw = {w: c * weights[w] for w, c in counts.items()}
        norm = sqrt(sum(v**2 for v in raw.values()))
        vectors[key] = {w: v / norm for w, v in raw.items()}

    def similarity(key):
        return sum(
            value * vectors[key].get(w, 0) for w, value in vectors[incident].items()
        )

    return sorted((k for k in texts if k != incident), key=similarity, reverse=True)


def count(paths, budget):
    return {method: sum(path[:budget]) for method, path in paths.items()}


def transfer():
    archive = hold_study.ARCHIVE.with_name("public-holds.json")
    saved = json.loads(archive.read_text("utf8"))
    overblocking.verify(saved, replay=False)
    catalog = public_checks.filter_catalog()
    texts = {k: public_checks.sample(k).quote.text for k in catalog}
    result = {}
    for group, terms in overblocking.GROUPS.items():
        totals = {3: Counter(), 8: Counter()}
        for term in terms:
            row = saved["rows"][term]
            first = row["incident"]
            if not first:
                continue
            held = set(row["held"])
            history = {first: True}
            paths = {
                "previous": [v for _, v in row["paths"]["feedback"]],
                "retrieval": [k in held for k in retrieval(texts, first)[:8]],
                "static": [k in held for k in order(catalog, history)[:8]],
                "feedback": [],
            }
            for _ in range(8):
                key = order(catalog, history)[0]
                history[key] = key in held
                paths["feedback"].append(history[key])
            for budget, values in totals.items():
                values.update(count(paths, budget))
        result[group] = {str(b): dict(s) for b, s in totals.items()}
    return result


def dashboard(report):
    hold_study.verify(report)
    baseline = {}
    for group, rows in report["rows"].items():
        paths = []
        for row in rows:
            texts, incident, _ = protocol.scenario(group, row["index"])
            ranked = retrieval(dict(enumerate(texts)), incident)
            paths.append([k in row["held"] for k in ranked[: protocol.BUDGET]])
        baseline[group] = [
            sum(sum(path[:i]) for path in paths) for i in range(1, protocol.BUDGET + 1)
        ]
    return {k: v for k, v in report.items() if k != "rows"} | {
        "retrieval": baseline,
        "northstar": transfer(),
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--export", type=Path)
    args = parser.parse_args()
    summary = dashboard(json.loads(hold_study.ARCHIVE.read_text("utf8")))
    if args.export:
        with args.export.open("x", encoding="utf8") as output:
            json.dump(summary, output, indent=2)
            output.write("\n")
    elif json.loads(SUMMARY.read_text("utf8")) != summary:
        raise ValueError("Dashboard summary does not reproduce")
    print(summary["retrieval"], summary["northstar"])
