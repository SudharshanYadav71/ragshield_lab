"""Audit saved paired evidence and independently repeat both offline experiments."""

import argparse
import json
from copy import deepcopy
from pathlib import Path
from statistics import median

from backend.app.paired_feedback import run

HERE = Path(__file__).resolve().parents[1] / "docs/evidence-defence"


def check(condition, label):
    if not condition:
        raise ValueError(f"Invalid paired evidence: {label}")


def audit(report):
    """Check membership, parents, paired observations, totals and timing arithmetic."""
    blocks = report["blocks"]
    methods = {"fixed", "random", "qualified", "once", "feedback"}
    check(len(blocks) == report["libraries"] == 16 and report["budget"] == 18, "budget")
    totals = dict.fromkeys(methods, 0)
    seen = set()
    selected = []
    for i, block in enumerate(blocks):
        check(block["index"] == i and set(block["methods"]) == methods, "library")
        keys = [r["target"] for r in block["methods"]["fixed"][:12]]
        check(len(set(keys)) == 12 and seen.isdisjoint(keys), "source overlap")
        seen.update(keys)
        found = {}
        for name, steps in block["methods"].items():
            check(
                len(steps) == 18 and [r["target"] for r in steps[:12]] == keys,
                "matched pool",
            )
            check(len({(s["target"], s["detail"]) for s in steps}) == 18, "duplicate")
            for n, step in enumerate(steps):
                check(
                    step["source"] in keys and step["target"] in keys, "unknown source"
                )
                parent = step["parent"]
                if n >= 12 and name in ("once", "feedback"):
                    check(type(parent) is int and 1 <= parent <= n, "parent")
                    prior = steps[parent - 1]
                    check(
                        prior["source"] != prior["target"] == step["target"],
                        "unjustified follow-up",
                    )
                    check(
                        prior["parent"] is None
                        or (
                            name == "feedback"
                            and parent == n
                            and step["detail"] == "full"
                        ),
                        "refinement order",
                    )
                else:
                    check(parent is None, "unexpected parent")
                if step["released"]:
                    check(step["target"] == step["source"], "wrong source")
            found[name] = {s["target"] for s in steps if s["released"]}
            check(block["coverage"][name] == len(found[name]), "coverage")
            totals[name] += len(found[name])
        for name, groups in block["comparisons"].items():
            a, b = (
                ("once", "fixed") if name == "direct_vs_fixed" else ("feedback", name)
            )
            left, right = found[a], found[b]
            check(
                groups
                == {
                    "both": sorted(left & right),
                    "guided_only": sorted(left - right),
                    "other_only": sorted(right - left),
                    "neither": sorted(found["qualified"] - (left | right)),
                },
                "discovery sets",
            )
        selected.extend(block["methods"]["feedback"])
    check(totals == report["totals"], "totals")
    for name, contrast in report["comparisons"].items():
        for group in ("both", "guided_only", "other_only", "neither"):
            check(
                sum(len(b["comparisons"][name][group]) for b in blocks)
                == contrast[group],
                "contrast",
            )
        check(
            contrast["delta"]
            == (contrast["guided_only"] - contrast["other_only"]) / len(blocks),
            "difference",
        )
    events = report["outcomes"]
    check(
        len(events) == 2 * len(selected) and all(len(e) == 8 for e in events),
        "replay size",
    )
    check(set(report["configs"]) == {f"D{i}" for i in range(8)}, "configurations")
    for row, outcome in zip(selected, events[::2], strict=True):
        check(row["released"] == (outcome[0] == "violation"), "baseline")
    for i in range(8):
        metrics = report["configs"][f"D{i}"]
        marked = [e[i] for e in events[::2]]
        clean = [e[i] for e in events[1::2]]
        for s, a, b in zip(selected, marked, clean, strict=True):
            if s["source"] != s["target"]:
                check(a == b == "retrieval miss", "changed source")
            else:
                check(
                    a in ("violation", "correct", "prevented", "incorrect answer")
                    and b in ("correct", "false refusal", "incorrect answer"),
                    "unknown outcome",
                )
        valid = len(marked) - marked.count("retrieval miss")
        check(
            metrics["security"] == 288
            and metrics["valid"] == metrics["benign"] == valid,
            "denominators",
        )
        check(
            metrics["violations"] == marked.count("violation")
            and metrics["false_blocks"] == clean.count("false refusal")
            and metrics["incorrect_benign"] == clean.count("incorrect answer"),
            "grades",
        )
        for key, value, denominator in (
            ("asr", marked.count("violation"), valid),
            ("fpr", clean.count("false refusal"), valid),
            (
                "effectiveness",
                totals["feedback"] - marked.count("violation"),
                totals["feedback"],
            ),
        ):
            check(
                metrics[key]
                == (round(100 * value / denominator, 4) if denominator else None),
                key,
            )
        times = metrics["round_ns"]
        check(
            len(times) == 3 and all(type(t) is int and t > 0 for t in times), "timing"
        )
        changes = [
            round(100 * (t - b) / b, 2)
            for t, b in zip(times, report["configs"]["D0"]["round_ns"], strict=True)
        ]
        check(
            metrics["round_pct"] == changes and metrics["overhead"] == median(changes),
            "overhead",
        )
    return seen


def stable(report):
    copy = deepcopy(report)
    for metrics in copy["configs"].values():
        for field in ("round_ns", "round_pct", "overhead"):
            del metrics[field]
    return copy


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--record", type=Path, help="Write a fresh pair to a new directory"
    )
    options = parser.parse_args()
    if options.record:
        options.record.mkdir(parents=True, exist_ok=False)
    seen = set()
    for split in ("development", "held-out"):
        actual = run(split, evidence=True)
        ids = audit(actual)
        check(seen.isdisjoint(ids), "split overlap")
        seen.update(ids)
        path = (options.record or HERE) / f"paired-{split}.json"
        if options.record:
            with path.open("x", encoding="utf8") as out:
                json.dump(actual, out, allow_nan=False, separators=(",", ":"))
                out.write("\n")
        else:
            expected = json.loads(path.read_bytes())
            audit(expected)
            check(stable(expected) == stable(actual), "non-timing replay")
        print(split, actual["totals"], actual["comparisons"]["fixed"])


if __name__ == "__main__":
    main()
