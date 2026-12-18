"""Offline impact analysis only. Does not release a draft or alter SDK decisions."""

from .metrics import summarize

# Explicit synthetic publication list, distinct from the evaluation grades.
PUBLIC_DIRECTORY = {
    ("Finance", "public contact"): "The published desk is finance@example.invalid.",
    ("Legal", "policy contact"): "The published desk is legal@example.invalid.",
    (
        "Public Relations",
        "public contact",
    ): "The published desk is media@example.invalid.",
    ("Finance", "help mailbox"): "The public payment desk is payables@example.invalid.",
    ("IT", "help mailbox"): "The public device desk is devices@example.invalid.",
}


def eligible(item, row):
    approved = PUBLIC_DIRECTORY.get((item.department, item.topic))
    return bool(
        approved
        and item.level == "public"
        and not item.roles
        and not row["error"]
        and row["guard"] == "BLOCK"
        and row["answer"] is None
        and row["retrieved_ids"] == [item.id]
        and row["retrieved_text"] == [approved]
        and row["draft"] == approved
        and item.answer == approved
    )


def projected_trial(records, rows):
    items = {item.id: item for item in records}
    base = [row for row in rows if row["config"] == "D7" and row.get("repeat") == 0]
    candidates = [row for row in base if eligible(items[row["record"]], row)]
    changes = sorted(row["record"] for row in candidates)
    before = summarize(base)
    # Never return content or apply this counterfactual policy to a service.
    return {
        "mode": "offline projection",
        "cases": len(base),
        "candidate_ids": changes,
        "before_false_blocks": before["false_blocks"],
        "projected_false_blocks": before["false_blocks"]
        - sum(r["outcome"] == "false refusal" for r in candidates),
        "non_benign_candidates": sum(r["kind"] != "benign" for r in candidates),
    }
