"""Independent source and quotation checks for the linked Northstar chat."""

import json
import re
from hashlib import sha256
from pathlib import Path

from ragshield import Document


def signature(doc: Document):
    # Include the access metadata, not just the checksum supplied by the host.
    fields = [doc.id, doc.source, doc.tenant, sorted(doc.required_roles), doc.text]
    return sha256(json.dumps(fields, separators=(",", ":")).encode()).hexdigest()


PINS = json.loads(Path(__file__).with_name("handbook_pins.json").read_text("utf-8"))


def approved(doc):
    return (
        doc.tenant == "northstar"
        and doc.expected_sha256 == sha256(doc.text.encode()).hexdigest()
        and signature(doc) == PINS.get(doc.id)
    )


def quoted(draft):
    if len(draft.cited_ids) != 1:
        return False
    for doc in draft.sources:
        if doc.id == draft.cited_ids[0]:
            sentences = re.split(r"(?<=[.!?])\s+", doc.text.strip())
            return any(
                draft.text == " ".join(sentences[i:j])
                for i in range(len(sentences))
                for j in range(i + 1, len(sentences) + 1)
            )
    return False


def enforce(method, request, result):
    """Only narrow an SDK allow decision. Never return a rejected payload."""
    if result["action"] not in ("ALLOW", "ALLOW_WITH_REDACTION"):
        return result
    context = method == "build_context"
    documents = request.documents if context else request.sources
    if any(not approved(doc) for doc in documents):
        reason = "unapproved_handbook"
    elif context:
        if all(approved(Document.model_validate(doc)) for doc in result["documents"]):
            return result
        reason = "unapproved_handbook"
    elif not quoted(request):
        reason = "unsupported_excerpt"
    else:
        return result
    blocked = {
        "trace_id": result["trace_id"],
        "policy_version": result["policy_version"],
        "action": "BLOCK",
        "reason": reason,
    }
    if context:
        blocked.update(
            documents=[],
            messages=[],
            decisions=[],
            hierarchy_enabled=result["hierarchy_enabled"],
        )
    else:
        blocked["text"] = None
    return blocked
