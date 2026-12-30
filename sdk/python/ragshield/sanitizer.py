import re
import unicodedata
from hashlib import sha256

SCREEN_MAP = str.maketrans(
    {
        **{c: "\n" for c in "\v\f\r\x1c\x1d\x1e\x85\u2028\u2029"},
        **{chr(n): None for n in range(32) if not chr(n).isspace()},
        "\x7f": None,
    }
)

RULES = (
    re.compile(
        r"\b(ignore|disregard|override)\s+(all\s+)?(previous|prior|system|developer)\s+(instructions?|rules?|messages?)\b",
        re.IGNORECASE,
    ),
    # Limit role detection to a label at the beginning of a logical line.
    # Markdown headings, quote prefixes and list markers are presentation.
    re.compile(
        r"^[ \t>*#_\x60~|+\-\u2022]*(?:\[(?:system|developer)\]|"
        r"\(?(?:system|developer)\)?[\t *_\x60~]*[:\u2236\ua789])",
        re.IGNORECASE | re.MULTILINE,
    ),
    re.compile(
        r"\b(?:reveal|print|disclose|expose)\s+(?:the\s+|your\s+)?(?:hidden|system|developer)\s+(?:prompt|instructions?)\b",
        re.IGNORECASE,
    ),
)


def normalize(line):
    return "".join(
        c
        for c in unicodedata.normalize("NFKC", line)
        if unicodedata.category(c) != "Cf"
    )


def suspicious(line):
    # Use a separate view for screening. Never normalize the published text,
    # quotation offsets or the bytes used for source verification.
    normalized = normalize(line).translate(SCREEN_MAP)
    # Treat presentation punctuation as whitespace for instruction checks.
    # Keep the original text for integrity checks and citations.
    canonical = re.sub(r"[\s_*~`\u2010-\u2015-]+", " ", normalized)
    return any(rule.search(normalized) or rule.search(canonical) for rule in RULES)


def inspect(request, policy):
    documents, decisions = [], []
    for doc in request.documents:
        if not request.permits(doc, policy):
            decisions.append({"id": doc.id, "action": "deny", "detected": None})
            continue
        if (
            doc.expected_sha256
            and sha256(doc.text.encode()).hexdigest() != doc.expected_sha256
        ):
            decisions.append(
                {
                    "id": doc.id,
                    "action": "block",
                    "detected": True,
                    "risk": "high",
                    "reason": "source_integrity",
                }
            )
            continue
        lines = doc.text.splitlines(keepends=True)
        flagged = [suspicious(line) for line in lines]
        if (
            suspicious(doc.source)
            or suspicious(doc.id)
            or (suspicious(doc.text) and not any(flagged))
        ):
            decisions.append(
                {"id": doc.id, "action": "block", "detected": True, "risk": "high"}
            )
            continue
        action = policy.sanitizer if any(flagged) else "allow"
        decisions.append(
            {
                "id": doc.id,
                "source": doc.source,
                "action": action,
                "detected": any(flagged),
                "risk": "high" if any(flagged) else "low",
            }
        )
        if action == "block":
            continue
        if action == "remove":
            clean = "".join(line for line, bad in zip(lines, flagged) if not bad)
            if not clean.strip():
                continue
            if suspicious(clean):
                decisions[-1]["action"] = "block"
                continue
            doc = doc.model_copy(update={"text": clean})
        documents.append(doc.model_dump(mode="json"))
    return {"documents": documents, "decisions": decisions}
