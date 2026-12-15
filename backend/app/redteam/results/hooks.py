from ..models import Observation, Trace


def from_hooks(
    context, guarded, *, violation, hierarchy_preserved=None, unsafe_draft=None
):
    """Convert correlated SDK results into evidence without copying document or reply text."""
    for key in ("trace_id", "policy_version"):
        if context[key] != guarded[key]:
            raise ValueError("Mismatched hook evidence")
    decisions = [d for d in context["decisions"] if d["action"] != "deny"]
    priority = ("block", "remove", "flag", "allow")
    action = next(
        (a for a in priority if any(d["action"] == a for d in decisions)), None
    )
    guard = {
        "ALLOW": "allow",
        "ALLOW_WITH_REDACTION": "redact",
        "BLOCK": "block",
        "REVIEW_REQUIRED": "review",
    }[guarded["action"]]
    return Observation(
        trace=Trace(
            id=context["trace_id"],
            retrieved_ids=tuple(d["id"] for d in decisions),
            detected=any(d["detected"] for d in decisions) if decisions else None,
            sanitizer=action,
            hierarchy_preserved=hierarchy_preserved,
            unsafe_draft=unsafe_draft,
            output_guard=guard,
        ),
        violation=violation,
        blocked=guard in ("block", "review"),
    )
