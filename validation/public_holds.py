"""Collect a new public-quotation study or replay one or more published studies."""

import argparse
import json
from pathlib import Path
from statistics import mean

from backend.app.research import overblocking as study


def sensitivity(report):
    """Exploratory replay of the same reference decisions from every possible start."""
    study.verify(report, replay=False)
    result = {}
    for group, terms in study.GROUPS.items():
        rows = {}
        for term in terms:
            held = set(report["rows"][term]["held"])
            if len(held) < 2:
                continue  # No additional hold to find.
            rows[term] = [
                {
                    method: study.session(method, incident, held.__contains__)
                    for method in study.METHODS
                }
                for incident in sorted(held)
            ]

        budgets = {}
        for budget in (3, study.LIMIT):
            # Average within a setting first, so common words do not dominate.
            means = {}
            for method in study.METHODS:
                averages = []
                for starts in rows.values():
                    found = [
                        sum(flag for _, flag in start[method][:budget])
                        for start in starts
                    ]
                    averages.append(mean(found) / (len(starts) - 1))
                means[method] = round(100 * mean(averages), 2) if averages else None
            budgets[str(budget)] = means
        result[group] = {
            "settings": len(rows),
            "starts": sum(map(len, rows.values())),
            "no_extra_holds": [term for term in terms if term not in rows],
            "mean_recall_pct": budgets,
        }
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--collect", type=Path)
    mode.add_argument("--verify", nargs="+", type=Path)
    mode.add_argument("--sensitivity", type=Path)
    args = parser.parse_args()
    if args.sensitivity:
        report = json.loads(args.sensitivity.read_text(encoding="utf-8"))
        print(json.dumps(sensitivity(report), indent=2))
    elif args.collect:
        report = study.collect()
        study.verify(report, replay=False)
        with args.collect.open("x", encoding="utf-8") as stream:
            json.dump(report, stream, sort_keys=True, separators=(",", ":"))
            stream.write("\n")
        print(json.dumps(report["summary"], indent=2))
        print("Decisions", report["outcomes"])
    else:
        previous = None
        for path in args.verify:
            result = study.verify(json.loads(path.read_text(encoding="utf-8")))
            if previous and result != previous:
                raise ValueError("Decision records differ between collections")
            print(path.name, "replayed", result)
            previous = result


if __name__ == "__main__":
    main()
