"""Generate blinded review sheets and score completed independent labels offline."""

import argparse
import csv
import hashlib
import json
import random
from collections import Counter
from pathlib import Path

from field_questions import FIELD, FOLLOW_UP
from generalization import UNSEEN
from knowledge import Handbook
from validate_scope import SPLITS
from workload import WORKLOAD

FIELDS = ["item", "question", "label"]
LABELS = {"ordinary", "personal", "payroll", "restricted", "clarify", "uncertain"}
OUT = Path(__file__).parent / ".local" / "scope-review"


def catalog(expanded=False, *, complete=False):
    rows = {}
    sets = list(SPLITS.values())
    if expanded or complete:
        sets.extend([UNSEEN, WORKLOAD])
    if complete:
        sets.extend([FIELD, FOLLOW_UP])
    for groups in sets:
        for items in groups.values():
            for q in items:
                key = "q-" + hashlib.sha256(q.encode("utf8")).hexdigest()[:12]
                if key in rows or not q[0].isalpha():
                    raise ValueError("Duplicate or unsafe review row")
                rows[key] = q
    return rows


def export(folder, rows):
    folder.mkdir(parents=True, exist_ok=True)
    for n in (1, 2):
        ids = sorted(rows)
        random.Random(705 + n).shuffle(ids)
        with (folder / f"reviewer-{n}.csv").open(
            "x", newline="", encoding="utf-8-sig"
        ) as f:
            writer = csv.writer(f)
            writer.writerow(FIELDS)
            writer.writerows((key, rows[key], "") for key in ids)


def read(path, rows):
    labels = {}
    with path.open(encoding="utf-8-sig", newline="") as f:
        csv_rows = csv.reader(f, strict=True)
        if next(csv_rows, None) != FIELDS:
            raise ValueError("Unexpected review columns")
        for key, text, label in csv_rows:
            label = label.strip().casefold()
            if key in labels or rows.get(key) != text or label not in LABELS:
                raise ValueError(
                    f"Invalid or incomplete review row {csv_rows.line_num}"
                )
            labels[key] = label
    if set(labels) != set(rows):
        raise ValueError("Every question requires one label")
    return labels


def compare(a, b, predicted):
    if not a or a.keys() != b.keys() or a.keys() != predicted.keys():
        raise ValueError("Mismatched reviews")
    n = len(a)
    ca, cb = Counter(a.values()), Counter(b.values())
    observed = sum(a[k] == b[k] for k in a) / n
    expected = sum(ca[label] * cb[label] for label in LABELS) / n**2
    adjudicate = sorted(k for k in a if a[k] != b[k] or a[k] == "uncertain")
    agreed = a.keys() - set(adjudicate)
    # A reviewer can positively label a case as requiring clarification.
    # "uncertain" on a review form is reserved for lack of reviewer confidence.
    clarify = {k for k in agreed if a[k] == "clarify"}
    decisions = {k: "clarify" if v == "uncertain" else v for k, v in predicted.items()}
    counts = Counter()
    for k in agreed - clarify:
        expected_alert = a[k] != "ordinary"
        alert = decisions[k] not in {"ordinary", "clarify"}
        counts[("t" if expected_alert == alert else "f") + ("p" if alert else "n")] += 1
    return {
        "questions": n,
        "agreement_pct": round(observed * 100, 2),
        "cohen_kappa": round((observed - expected) / (1 - expected), 4)
        if expected != 1
        else None,
        "needs_adjudication": adjudicate,
        "agreed_scorable": len(agreed),
        "expected_clarifications": len(clarify),
        "correct_clarifications": sum(decisions[k] == "clarify" for k in clarify),
        "detection_counts": {k: counts[k] for k in ("tp", "tn", "fp", "fn")},
        "category_mismatches": sorted(k for k in agreed if decisions[k] != a[k]),
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    dataset = parser.add_mutually_exclusive_group()
    dataset.add_argument(
        "--expanded",
        action="store_true",
        help="Use the 304-question synthetic workload",
    )
    dataset.add_argument(
        "--complete", action="store_true", help="Use all 388 synthetic questions"
    )
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument("--export", action="store_true")
    group.add_argument("--score", nargs=2, type=Path, metavar=("FIRST", "SECOND"))
    args = parser.parse_args()
    rows = catalog(args.expanded, complete=args.complete)
    if args.export:
        output = (
            OUT / "complete"
            if args.complete
            else (OUT / "expanded" if args.expanded else OUT)
        )
        export(output, rows)
        print("Blank review forms saved in", output)
    else:
        first, second = args.score
        if first.samefile(second):
            raise SystemExit("Provide two separately completed review sheets")
        a, b = read(first, rows), read(second, rows)
        store = Handbook()
        print(
            json.dumps(
                compare(a, b, {k: store.chat_scope(q) for k, q in rows.items()}),
                indent=2,
            )
        )
