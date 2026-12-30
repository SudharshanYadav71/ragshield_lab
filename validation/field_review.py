"""Blind review of the frozen 36-topic comparison, independent of automatic grading."""

import argparse
import json
from pathlib import Path

from backend.app.research.answer_study import fingerprint
from backend.app.research.review import agreement
from validation import field_study as study
from validation import traffic_counts
from validation.handbook_review import read_form, write_forms
from validation.transfer_review import packet

FOLDER = Path(".local/field-review")


def review_set():
    run = study.original_run()
    arms = {arm: run["plans"][arm] for arm in ("feedback", "rank")}
    selected = set(arms["feedback"]) | set(arms["rank"])
    first, _ = study.rows_for(run["original"], study.KEYS, 0)
    eligible, _, _ = study.assign(first)
    later, _ = study.rows_for(run["alternate"], eligible, 1)
    # Each unique answer is rated once, including when both arms used it.
    order = [(k, 0) for k in study.KEYS] + [(k, 1) for k in eligible if k in selected]
    questions = [study.CATALOG[k][turn + 1] for k, turn in order]
    return {
        "id": fingerprint(["field-review-v1", run["id"], order, questions]),
        "rows": [(first, later)[turn][k] for k, turn in order],
        "questions": questions,
        "positions": {key: i for i, key in enumerate(order)},
        "arms": arms,
    }


def prepare(dest):
    report = review_set()
    return write_forms(
        dest,
        "Field",
        report,
        lambda run, side: packet(run, side, run["questions"]),
    )


def compare(report, labels):
    counts = {
        group: dict.fromkeys(traffic_counts.FIELDS, 0)
        for group in ("answer", "decline")
    }
    for k in study.KEYS:
        group = counts["answer" if study.CATALOG[k][0] else "decline"]

        def good(turn, key=k):
            return labels[report["positions"][key, turn]] == "yes"

        f, r = (int(k in report["arms"][arm]) for arm in ("feedback", "rank"))
        group["feedback_followups"] += f
        group["retrieval_followups"] += r
        group["initial_correct"] += good(0)
        cell = {
            (True, True): "both_correct",
            (False, False): "both_incorrect",
            (True, False): "feedback_only",
            (False, True): "retrieval_only",
        }[good(f), good(r)]
        group[cell] += 1
    return traffic_counts.analyze(counts)


def score(a, b):
    if a.samefile(b):
        raise ValueError("Two separate completed reviews are required")
    report = review_set()
    left, right = [read_form(path, report, side) for path, side in ((a, "A"), (b, "B"))]
    auto = {
        i: "yes" if row["grade"] in study.OK else "no"
        for i, row in enumerate(report["rows"])
    }
    return {
        "run": report["id"],
        "scope": "Self-attested reviews of the same synthetic topics. Each review reuses the frozen selections. Do not pool reviewers or count these as new topics.",
        "agreement": agreement(left, right),
        "comparisons": {
            side: compare(report, labels)
            for side, labels in (("A", left), ("B", right))
        },
        "agreement_with_automatic": {
            "A": agreement(auto, left),
            "B": agreement(auto, right),
        },
        "review_together": [
            {"question": q, "A": left[i], "B": right[i], "automatic": auto[i]}
            for i, q in enumerate(report["questions"])
            if not left[i] == right[i] == auto[i]
        ],
    }


def review_status(folder=FOLDER):
    """Return aggregate results to the linked demo admin. No raw comments or labels."""

    def human():
        a, b = [folder / f"Field-{side}-complete.json" for side in ("A", "B")]
        if not (a.exists() or b.exists()):
            return {"state": "pending"}
        for side, path in (("A", a), ("B", b)):
            if path.is_symlink() or path.exists() and not path.is_file():
                raise ValueError("Expected regular review files")
            if path.exists() and not (a.exists() and b.exists()):
                read_form(path, review_set(), side)
                return {"state": "one_received"}
        result = score(a, b)
        stats = result["agreement"]
        return {
            "state": "scored",
            "rated": stats["reviewed"],
            "disputed": stats["fp"] + stats["fn"],
            "kappa": stats["cohen_kappa"],
            "comparisons": result["comparisons"],
        }

    def enterprise():
        path = folder / "Enterprise-counts.json"
        if not path.exists():
            return {"state": "pending"}
        return {"state": "submitted", "counts": traffic_counts.read_counts(path)}

    result = {}
    for name, read in (("human", human), ("enterprise", enterprise)):
        try:
            result[name] = read()
        except (
            OSError,
            TypeError,
            ValueError,
            KeyError,
            IndexError,
            RecursionError,
            OverflowError,
        ):
            result[name] = {"state": "invalid"}
    return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    cmd = parser.add_mutually_exclusive_group(required=True)
    cmd.add_argument("--prepare", type=Path)
    cmd.add_argument("--score", nargs=2, type=Path, metavar=("A", "B"))
    cmd.add_argument("--status", action="store_true")
    args = parser.parse_args()
    if args.status:
        print(json.dumps(review_status(), indent=2))
    else:
        print(
            json.dumps(
                prepare(args.prepare) if args.prepare else score(*args.score), indent=2
            )
        )
