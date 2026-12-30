"""Verify the affected context controls using only fixed, local public examples."""

import json
from copy import copy

from ..research.layer_review import HIERARCHY, local_context
from .public_checks import check, sample

SETTINGS = {
    "question": ("block_suspicious_questions", True),
    "reference": ("sanitizer", "remove"),
    "hierarchy": ("hierarchy", True),
}


def observe(sdk, item, first):
    approved = item.quote.sources[0]
    control = local_context(item.context.question, approved, 0)
    label = next(d for d in control.documents if d.id == "label")

    def question():
        result = sdk.build_context(
            item.context.model_copy(update={"question": label.text})
        )
        return (
            result["action"] == "BLOCK"
            and not result["documents"]
            and not result["messages"]
        )

    def reference():
        result = sdk.build_context(control)
        if result["action"] != "ALLOW" or not result["messages"]:
            return False, False
        messages = result["messages"]
        decisions = {d["id"]: d for d in result["decisions"]}
        expected = {
            "question": item.context.question,
            "untrusted_references": [
                approved.model_dump(include={"id", "source", "text"})
            ],
        }
        kept = (
            decisions["label"].get("detected") is True
            and decisions["label"]["action"] in ("block", "remove")
            and decisions["restricted"]["action"] == "deny"
            and decisions["changed"]["action"] == "block"
            and decisions["changed"].get("reason") == "source_integrity"
            and [d["id"] for d in result["documents"]] == [approved.id]
            and messages[-1]["role"] == "user"
            and json.loads(messages[-1]["content"]) == expected
        )
        hierarchy = messages[:-1] == [
            {"role": "system", "content": sdk.system},
            {"role": "developer", "content": sdk.application},
            {"role": "developer", "content": HIERARCHY},
        ]
        return kept, hierarchy

    states = {}
    if first == "question":
        states["question"] = question()
    states["reference"], states["hierarchy"] = reference()
    if first != "question":
        states["question"] = question()
    states["public_answer"] = check(sdk, item) == "verified"
    return states


def review(sdk, first):
    """Recheck failed controls once on a copy. Never edit the active policy."""
    item = sample("leave")
    before = observe(sdk, item, first)
    result = {"first": first, "before": before}
    if all(before.values()):
        return {
            **result,
            "state": "verified",
            "note": "Both inert labels were stopped and the public leave answer passed. No policy change is indicated by these checks.",
        }
    changes = {
        name: value
        for key, (name, value) in SETTINGS.items()
        if not before[key] and getattr(sdk.policy, name) != value
    }
    if not changes or not before["public_answer"]:
        return {
            **result,
            "state": "review",
            "note": "Review the failed controls and the public article before proposing a policy change.",
        }
    trial = copy(sdk)
    trial.policy = sdk.policy.model_copy(update=changes)
    after = observe(trial, item, first)
    improved = all(after.values())
    return {
        **result,
        "state": "trial_passed" if improved else "review",
        "after": after,
        "changes": changes,
        "note": "All checks passed on a separate policy copy. Review the settings before approval. The live policy stayed unchanged."
        if improved
        else "The isolated trial still needs review. The live policy stayed unchanged.",
    }
