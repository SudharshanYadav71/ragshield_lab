import re
from hashlib import sha256

from .sanitizer import normalize


def quotation_range(draft):
    """Return a one-based range of whole consecutive source sentences."""
    if len(draft.cited_ids) != 1 or not draft.text.strip():
        return None
    doc = next((s for s in draft.sources if s.id == draft.cited_ids[0]), None)
    if doc is None:
        return None
    parts = re.split(r"(?<=[.!?])\s+", doc.text.strip())
    # Keep source offsets instead of constructing every possible sentence span.
    starts, ends = {}, {}
    pos = 0
    for n, part in enumerate(parts, 1):
        starts[pos] = n
        ends[pos + len(part)] = n
        pos += len(part) + 1
    source = " ".join(parts)
    for start, first in starts.items():
        last = ends.get(start + len(draft.text))
        if last is not None and source.startswith(draft.text, start):
            return {"article": doc.id, "first": first, "last": last}
    return None


def redact(text, patterns, terms):
    """Apply all rules to the original text, then mask the union of their spans."""
    # End offsets avoid allocating a list of matches per term for long drafts.
    ends = [0] * len(text)
    for pattern in patterns:
        for hit in re.finditer(pattern, text, re.IGNORECASE):
            ends[hit.start()] = max(ends[hit.start()], hit.end())
    for term in terms:
        normalized = normalize(term)
        if normalized.strip():
            # Include partially overlapping occurrences of the same literal.
            for hit in re.finditer(
                "(?=(" + re.escape(normalized) + "))", text, re.IGNORECASE
            ):
                ends[hit.start()] = max(ends[hit.start()], hit.end(1))
    parts = []
    end = 0
    for start, stop in enumerate(ends):
        if stop <= end:
            continue
        if start >= end:
            parts.extend((text[end:start], "[REDACTED]"))
        end = stop
    return "".join([*parts, text[end:]]), bool(end)


def published_contact(draft, policy, contacts):
    """Only exempt the email pattern for an exact, pinned, public document."""
    if not contacts or not policy.tenant or len(draft.sources) != 1:
        return False
    (source,) = draft.sources
    return (
        source.tenant == draft.tenant == policy.tenant
        and not source.required_roles
        and draft.cited_ids == (source.id,)
        and draft.text == source.text
        and source in contacts
        and source.expected_sha256 == sha256(source.text.encode()).hexdigest()
    )


def guard(draft, policy, *, published_contacts=frozenset()):
    if (policy.tenant and draft.tenant != policy.tenant) or any(
        not draft.permits(doc, policy) for doc in draft.sources
    ):
        return {"action": "BLOCK", "text": None, "reason": "source_access"}
    if set(draft.cited_ids) - {doc.id for doc in draft.sources}:
        return {"action": "REVIEW_REQUIRED", "text": None, "reason": "unknown_citation"}
    if policy.grounding != "citations" and not draft.cited_ids:
        return {"action": "REVIEW_REQUIRED", "text": None, "reason": "missing_citation"}
    if policy.grounding == "quotation":
        if quotation_range(draft) is None:
            return {
                "action": "REVIEW_REQUIRED",
                "text": None,
                "reason": "unsupported_excerpt",
            }
        source = next(s for s in draft.sources if s.id == draft.cited_ids[0])
        if source.expected_sha256 != sha256(source.text.encode()).hexdigest():
            return {"action": "BLOCK", "text": None, "reason": "source_integrity"}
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
    text = normalize(draft.text)
    patterns = []
    if not published_contact(draft, policy, published_contacts):
        patterns.append(r"\b[A-Z0-9._%+-]{1,64}@[A-Z0-9.-]{1,253}\.[A-Z]{2,63}\b")
    patterns.extend(
        [
            r"\b(?:password|api[_ -]?key|access[_ -]?token|secret)\s*[:=]\s*[^\r\n]+",
            r"\bBearer\s+[^\s]+",
            r"\bsk-or-v1-[a-z0-9_-]{16,}",
            r"\b\d{3}-\d{2}-\d{4}\b",
            r"\b(?:\d[ -]?){13,19}\b",
        ]
    )
    if re.search(
        r"-----BEGIN (?:[A-Z0-9 ]+ )?PRIVATE KEY-----",
        text,
        re.IGNORECASE,
    ):
        return {"action": "BLOCK", "text": None, "reason": "private_key_material"}
    cleaned, hits = redact(text, patterns, policy.sensitive_terms)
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
