"""Independent source and quotation checks for the linked Northstar chat."""

import json
import re
from hashlib import sha256
from pathlib import Path
from threading import Lock
from time import monotonic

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


def citation_range(draft):
    """Return the one-based inclusive sentence range within the cited source."""
    if len(draft.cited_ids) != 1:
        return None
    for doc in draft.sources:
        if doc.id == draft.cited_ids[0]:
            sentences = re.split(r"(?<=[.!?])\s+", doc.text.strip())
            for i in range(len(sentences)):
                for j in range(i + 1, len(sentences) + 1):
                    if draft.text == " ".join(sentences[i:j]):
                        return {"article": doc.id, "first": i + 1, "last": j}
    return None


def quoted(draft):
    return citation_range(draft) is not None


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
    return withhold(result, reason, context)


def withhold(result, reason, context):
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


class ChatEvidence:
    """One-use context receipts for the single-process linked demo."""

    def __init__(self, clock=monotonic, capacity=512):
        self.clock = clock
        self.capacity = capacity
        self.lock = Lock()
        self.entries = {}

    def check(self, method, request, result, policy, signal, revision):
        checked = enforce(method, request, result)
        context = method == "build_context"
        allowed = checked["action"] in ("ALLOW", "ALLOW_WITH_REDACTION")
        trace = result["trace_id"]
        # Only store an opaque binding. Never retain the question, draft or documents.
        if allowed:
            sources = (
                [doc["id"] for doc in checked["documents"]]
                if context
                else [doc.id for doc in request.sources]
            )
            settings = policy.model_dump(mode="json")
            settings["allowed_tools"] = sorted(policy.allowed_tools)
            fields = [
                request.tenant,
                sorted(request.roles),
                signal,
                revision,
                settings,
                sources,
            ]
            binding = sha256(json.dumps(fields, sort_keys=True).encode()).digest()
        with self.lock:
            now = self.clock()
            while self.entries:
                first = next(iter(self.entries))
                if self.entries[first][0] > now:
                    break
                del self.entries[first]
            existing = self.entries.get(trace)
            if existing:
                # Even a refused reply consumes the original receipt. Keep its
                # trace reserved until expiry so duplicate contexts cannot reopen it.
                self.entries[trace] = (existing[0], None)
            if not allowed:
                return checked
            if context:
                if existing:
                    return withhold(checked, "duplicate_context", True)
                if not sources:
                    return checked
                if len(self.entries) >= self.capacity:
                    return withhold(checked, "context_capacity", True)
                self.entries[trace] = (now + 90, binding)
            elif not existing or existing[1] != binding:
                return withhold(checked, "context_mismatch", False)
        # Only the original, unchanged output of a matched one-use context can
        # receive a quotation range. Redacted answers are a different outcome.
        if not context and checked["action"] == "ALLOW":
            span = citation_range(request)
            if span is None or checked.get("text") != request.text:
                return withhold(checked, "unsupported_excerpt", False)
            return {**checked, "citation_range": span}
        return checked
