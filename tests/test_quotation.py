from hashlib import sha256

import pytest
from ragshield import Defence, Document, Draft, Policy
from ragshield.output_guard import quotation_range

BODY = "First sentence.\nSecond sentence?  Last sentence!"
SOURCE = Document(
    id="doc",
    source="Handbook",
    text=BODY,
    expected_sha256=sha256(BODY.encode()).hexdigest(),
    tenant="demo",
    required_roles={"employee"},
)
RULES = Policy(grounding="quotation", tenant="demo")


def draft(text="Second sentence?", **changes):
    values = {
        "text": text,
        "roles": {"employee"},
        "tenant": "demo",
        "sources": [SOURCE],
        "cited_ids": ["doc"],
    }
    return Draft(**(values | changes))


def inspect(item, rules=RULES):
    return Defence(rules).inspect_response(item, "test")


@pytest.mark.parametrize(
    "text,first,last",
    [("Second sentence?", 2, 2), ("Second sentence? Last sentence!", 2, 3)],
)
def test_exact_quote(text, first, last):
    item = draft(text)
    assert quotation_range(item) == {"article": "doc", "first": first, "last": last}
    assert inspect(item)["text"] == text


@pytest.mark.parametrize(
    "item,reason",
    [
        (draft("Second"), "unsupported_excerpt"),
        (draft("First sentence. Last sentence!"), "unsupported_excerpt"),
        (draft(""), "unsupported_excerpt"),
        (draft(cited_ids=[]), "missing_citation"),
        (draft(cited_ids=["unknown"]), "unknown_citation"),
        (draft(cited_ids=["doc", "doc"]), "unsupported_excerpt"),
        (
            draft(sources=[SOURCE.model_copy(update={"expected_sha256": None})]),
            "source_integrity",
        ),
        (
            draft(sources=[SOURCE.model_copy(update={"text": "Second sentence?"})]),
            "source_integrity",
        ),
        (draft(roles=[]), "source_access"),
        (draft(tenant="another"), "source_access"),
    ],
)
def test_reject_invalid_quote_or_source(item, reason):
    result = inspect(item)
    assert result["text"] is None and result["reason"] == reason


def test_quote_does_not_exempt_sensitive_content():
    rules = RULES.model_copy(update={"sensitive_terms": ("Second",)})
    assert inspect(draft(), rules)["action"] == "BLOCK"
    result = inspect(draft(), rules.model_copy(update={"output": "redact"}))
    assert result["text"] == "[REDACTED] sentence?"
