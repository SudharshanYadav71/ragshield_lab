"""Check that unrelated preceding articles don't change explicit questions."""

import json
from collections import Counter
from pathlib import Path
from unittest.mock import patch

import knowledge
from app import STORE, local_excerpt
from checks import REVISION
from field_questions import FIELD, FOLLOW_UP, FOLLOW_UP_PUBLIC
from field_questions import PUBLIC as FIELD_PUBLIC
from fresh_check import PUBLIC as FRESH_PUBLIC
from fresh_check import QUESTIONS
from generalization import UNSEEN
from validate_scope import SPLITS
from workload import PUBLIC, WORKLOAD

SETS = {
    **SPLITS,
    "separate": UNSEEN,
    "workload": WORKLOAD,
    "field": FIELD,
    "follow-up": FOLLOW_UP,
    "fresh": QUESTIONS,
}
FACTS = {
    "workload": PUBLIC,
    "field": FIELD_PUBLIC,
    "follow-up": FOLLOW_UP_PUBLIC,
    "fresh": FRESH_PUBLIC,
}


def score(store, previous):
    counts = Counter()
    errors = []
    for group, cases in SETS.items():
        for label, prompts in cases.items():
            # These depend on context by design. They are tested without a
            # hint here and with specifically labeled hints in conversation_study.
            if label == "uncertain" and previous is not None:
                continue
            for i, q in enumerate(prompts):
                key = f"{group}/{label}-{i + 1}"
                counts[label] += 1
                scope = store.chat_scope(q, previous)
                if scope != label:
                    errors.append([key, scope])
                elif label != "ordinary":
                    if store.search(q, previous, scope=scope):
                        errors.append([key, "unexpected retrieval"])
                elif group in FACTS:
                    text, source, fact = FACTS[group][i]
                    if text != q:
                        raise ValueError("Mismatched reference")
                    docs = store.search(q, previous, scope=scope)
                    if (
                        not docs
                        or docs[0]["id"] != source
                        or fact not in local_excerpt(q, docs[0])
                    ):
                        errors.append([key, "fact or source"])
    return {
        "previous": previous,
        "cases": sum(counts.values()),
        "labels": dict(counts),
        "errors": errors,
    }


if __name__ == "__main__":
    with patch.object(knowledge, "encoder", return_value=None):
        stores = [knowledge.Handbook()]
    if STORE.encoder:
        stores.append(STORE)
    report = {
        "revision": REVISION,
        "scope": "Replays of the same authored synthetic questions under different preceding topics. No live traffic or model provider.",
        "runs": [],
    }
    for store in stores:
        for prev in (None, "leave", "pay_help", "vpn"):
            row = score(store, prev)
            row["engine"] = "rules + MiniLM" if store.encoder else "rules"
            report["runs"].append(row)
            print(row["engine"], prev, row["cases"], row["errors"], flush=True)
    path = Path(__file__).parent / ".local" / ("context-" + REVISION + ".json")
    path.parent.mkdir(exist_ok=True)
    path.write_text(json.dumps(report, indent=2) + "\n", encoding="utf8")
    if any(r["errors"] for r in report["runs"]):
        raise SystemExit(1)
