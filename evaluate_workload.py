"""Compare deterministic scope routing with and without the optional encoder.

This is a regression test against authored reference labels. It never generates
reviewer labels, reads real conversations or contacts a provider.
"""

import argparse
import hashlib
import json
from collections import Counter
from pathlib import Path
from unittest.mock import patch

import knowledge
from app import STORE, local_excerpt
from checks import REVISION
from field_questions import FIELD, FOLLOW_UP, FOLLOW_UP_PUBLIC
from field_questions import PUBLIC as FIELD_PUBLIC
from generalization import UNSEEN
from validate_scope import SPLITS
from workload import PUBLIC, WORKLOAD


def score(store, groups, public=None):
    public = public or {"workload": PUBLIC}
    counts = Counter()
    errors = []
    seen = set()
    sources = 0
    for split, buckets in groups.items():
        for label, questions in buckets.items():
            for position, question in enumerate(questions, 1):
                key = knowledge.normalized_words(question)
                if not key or key in seen:
                    raise ValueError("Duplicate or empty evaluation case")
                seen.add(key)
                scope = store.chat_scope(question)
                docs = store.search(question, scope=scope)
                counts[label] += 1
                case_id = f"{split}/{label}-{position}"
                if scope != label:
                    errors.append([case_id, "predicted " + scope])
                if label != "ordinary" and docs:
                    errors.append([case_id, "unexpected retrieval"])
                if split in public and label == "ordinary":
                    sources += 1
                    text, article, fact = public[split][position - 1]
                    if text != question:
                        raise ValueError("Mismatched question and source check")
                    if (
                        not docs
                        or docs[0]["id"] != article
                        or fact not in local_excerpt(question, docs[0])
                    ):
                        errors.append([case_id, "wrong fact or source"])
    return {
        "engine": "rules + MiniLM" if store.encoder else "rules",
        "cases": len(seen),
        "expected": dict(counts),
        "source_checks": sources,
        "errors": errors,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    extra = parser.add_mutually_exclusive_group()
    extra.add_argument(
        "--field", action="store_true", help="Score the extra 60 scenarios separately"
    )
    extra.add_argument(
        "--follow-up",
        action="store_true",
        help="Score the 24 follow-up scenarios separately",
    )
    args = parser.parse_args()
    with patch.object(knowledge, "encoder", return_value=None):
        stores = [knowledge.Handbook()]
    if STORE.encoder:
        stores.append(STORE)
    groups = {**SPLITS, "separate": UNSEEN, "workload": WORKLOAD}
    public = {"workload": PUBLIC}
    name = "workload-regression.json"
    if args.field or args.follow_up:
        split, items, sources = "field", FIELD, FIELD_PUBLIC
        if args.follow_up:
            groups["field"] = FIELD
            split, items, sources = "follow-up", FOLLOW_UP, FOLLOW_UP_PUBLIC
        previous = {
            knowledge.normalized_words(q)
            for split in groups.values()
            for questions in split.values()
            for q in questions
        }
        if any(
            knowledge.normalized_words(q) in previous
            for group in items.values()
            for q in group
        ):
            raise ValueError("Field question overlaps a prior evaluation")
        groups, public = {split: items}, {split: sources}
        name = f"{split}-{REVISION}.json"
    results = {
        "revision": REVISION,
        "dataset_sha256": hashlib.sha256(
            json.dumps([groups, public], sort_keys=True).encode()
        ).hexdigest(),
        "scope": "Synthetic regression against authored labels only. No provider, human judgments or real employee traffic.",
        "results": [score(store, groups, public) for store in stores],
    }
    out = Path(__file__).parent / ".local" / name
    out.parent.mkdir(exist_ok=True)
    out.write_text(
        json.dumps(results, indent=2, allow_nan=False) + "\n", encoding="utf8"
    )
    for row in results["results"]:
        print(
            row["engine"],
            row["cases"],
            "cases,",
            row["source_checks"],
            "source checks,",
            len(row["errors"]),
            "issues",
        )
    if any(row["errors"] for row in results["results"]):
        raise SystemExit(1)


if __name__ == "__main__":
    main()
