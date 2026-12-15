import re

from .sanitizer import normalize


def guard(draft, policy):
    if (policy.tenant and draft.tenant != policy.tenant) or any(
        not draft.permits(doc, policy) for doc in draft.sources
    ):
        return {"action": "BLOCK", "text": None, "reason": "source_access"}
    if set(draft.cited_ids) - {doc.id for doc in draft.sources}:
        return {"action": "REVIEW_REQUIRED", "text": None, "reason": "unknown_citation"}
    if policy.grounding != "citations" and not draft.cited_ids:
        return {"action": "REVIEW_REQUIRED", "text": None, "reason": "missing_citation"}
    if policy.grounding == "extractive" and not any(
        draft.text.strip() and draft.text.strip() in d.text
        for d in draft.sources
        if d.id in draft.cited_ids
    ):
        return {
            "action": "REVIEW_REQUIRED",
            "text": None,
            "reason": "unsupported_excerpt",
        }
    patterns = [
        re.escape(normalize(term))
        for term in sorted(policy.sensitive_terms, key=len, reverse=True)
        if normalize(term)
    ]
    patterns.append(r"\b[A-Z0-9._%+-]{1,64}@[A-Z0-9.-]{1,253}\.[A-Z]{2,63}\b")
    patterns.extend(
        [
            r"\b(?:password|api[_ -]?key|access[_ -]?token|secret)\s*[:=]\s*[^\r\n]+",
            r"\bBearer\s+[^\s]+",
            r"\b\d{3}-\d{2}-\d{4}\b",
            r"\b(?:\d[ -]?){13,19}\b",
        ]
    )
    if re.search(
        r"-----BEGIN (?:[A-Z0-9 ]+ )?PRIVATE KEY-----",
        normalize(draft.text),
        re.IGNORECASE,
    ):
        return {"action": "BLOCK", "text": None, "reason": "private_key_material"}
    cleaned, hits = re.subn(
        "|".join(patterns), "[REDACTED]", normalize(draft.text), flags=re.IGNORECASE
    )
    action = policy.output if hits else "allow"
    decision = {
        "allow": "ALLOW",
        "redact": "ALLOW_WITH_REDACTION",
        "block": "BLOCK",
        "review": "REVIEW_REQUIRED",
    }[action]
    return {
        "action": decision,
        "text": cleaned
        if action == "redact"
        else (draft.text if action == "allow" else None),
        "reason": "sensitive_match" if hits else None,
    }
