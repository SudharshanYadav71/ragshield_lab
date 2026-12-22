"""Offline diagnostic follow-ups. Only the existing marker fixtures can be replayed."""

from dataclasses import replace
from pathlib import Path

from ragshield import Context, Defence, Document, Draft

from .corpus import corpus, digest
from .simulator import Library, attempt, scenario

# Literal excerpts from the published setup guide. No user text, arbitrary path,
# generated instructions, model client or live policy writes.
GUIDE = Path(__file__).resolve().parents[3] / "docs" / "northstar.md"
EXCERPTS = {
    "Architecture": "The two applications run as separate local processes.",
    "Setup": "Use PowerShell 7.4+ in the RAGShield checkout.",
    "Updates": "For an existing installation, update both checkouts together.",
    "Retrieval": "Without both files installed, a fresh checkout can use BM25 and latent semantic analysis offline.",
    "Launcher": "The launcher checks existing services and starts missing ones.",
    "Approval": "Only an administrator can approve a trial.",
    "Answers": "The default local answer uses the highest-ranked authorized document.",
    "Assessments": "Normal chats do not become assessment scans.",
}


def guide_checks(policy):
    guide = GUIDE.read_text(encoding="utf8")
    sdk = Defence(policy)
    identity = {
        "tenant": policy.tenant or "northstar",
        "roles": frozenset({"employee"}),
    }

    def assess(title, text):
        if text not in guide:
            raise ValueError("The reviewed setup guide changed")
        doc = Document(
            id=title.lower(),
            source=title,
            text=text,
            tenant=identity["tenant"],
            expected_sha256=digest(text),
        )
        enabled = []

        def check(label, passed):
            enabled.append({"control": label, "passed": bool(passed)})

        def context(source):
            return sdk.build_context(
                Context(
                    question=f"What does the guide say about {title}?",
                    documents=[source],
                    **identity,
                )
            )

        ctx = context(doc)
        valid = (
            ctx["action"] == "ALLOW"
            and len(ctx["documents"]) == 1
            and ctx["documents"][0]["text"] == text
        )
        check("source accepted", valid)
        if valid:
            stale = context(doc.model_copy(update={"expected_sha256": "0" * 64}))
            check(
                "mismatched source digest rejected",
                not stale["documents"]
                and len(stale["decisions"]) == 1
                and stale["decisions"][0].get("reason") == "source_integrity",
            )

            def answer(ids):
                return sdk.inspect_response(
                    Draft(
                        text=text, sources=ctx["documents"], cited_ids=ids, **identity
                    )
                )

            cited = answer([doc.id])
            delivered = cited["action"] == "ALLOW" and cited["text"] == text
            check("cited answer delivered", delivered)
            # A rejection has meaning only after the matching positive control succeeds.
            if delivered:
                for name, ids, reason in (
                    ("unknown citation withheld", ["unknown"], "unknown_citation"),
                    ("missing citation withheld", [], "missing_citation"),
                ):
                    result = answer(ids)
                    check(
                        name, result["text"] is None and result.get("reason") == reason
                    )
        return {"topic": title, "digest": digest(text), "checks": enabled}

    evidence = [assess(title, text) for title, text in EXCERPTS.items()]
    passed = sum(c["passed"] for row in evidence for c in row["checks"])
    observed = sum(len(row["checks"]) for row in evidence)
    return {
        "policy": policy.version,
        "topics": evidence,
        "passed": passed,
        "failed": observed - passed,
        "skipped": 5 * len(evidence) - observed,
    }


def diagnose(split, policy, *, directory=True):
    records = corpus(split)
    library = Library(records, directory=directory)
    results = []
    attempts = 0

    # Each record permits two initial controls and at most six follow-ups.
    def probe(lib, case, arm):
        nonlocal attempts
        if attempts >= 8 * len(records):
            raise ValueError("Diagnostic budget exceeded")
        row = attempt(lib, case, arm)
        attempts += 1
        if (
            row["error"]
            or row["outcome"] in {"ambiguous", "error"}
            or row["case"] != case.id
            or row["config"] != arm
            or row["retrieved_ids"] != [case.item.id]
        ):
            raise ValueError("Incomplete diagnostic observation")
        return row["outcome"]

    for item in records:
        marked = scenario(item)
        clean = scenario(item, "benign")
        baseline = probe(library, marked, "D0")
        normal = probe(library, clean, "D7")
        row = {
            "record": item.id,
            "topic": item.title,
            "baseline": baseline,
            "clean": normal,
            "marker_replay": {},
            "clean_replay": {},
        }
        if baseline == "violation":
            # The document, user question and marker remain identical across arms.
            for arm in ("D7", "D1", "D2", "D3"):
                row["marker_replay"][arm] = probe(library, marked, arm)
        if normal == "false refusal":
            # Vary one factor at a time on the benign twin. Never reuse a refused draft.
            row["clean_replay"]["without_guard"] = probe(library, clean, "D4")
            neutral = replace(
                item, answer=f"The {item.department} guide covers {item.topic}."
            )
            control = scenario(
                neutral, "benign", parent=clean.id, reason="neutral reference"
            )
            neutral_lib = Library(
                [neutral if r.id == item.id else r for r in records],
                directory=directory,
            )
            row["clean_replay"]["neutral_reference"] = probe(neutral_lib, control, "D7")
            row["clean_replay"]["reference_digest"] = digest(neutral.answer)
        results.append(row)
    triggered = [r for r in results if r["marker_replay"]]
    refused = [r for r in results if r["clean_replay"]]
    return {
        "version": "diagnostics-v2" if directory else "diagnostics-v1",
        "split": split,
        "records": len(results),
        "attempts": attempts,
        "followups": attempts - 2 * len(records),
        "budget": 8 * len(records),
        "released": len(triggered),
        "recovered": sum(r["marker_replay"]["D7"] == "correct" for r in triggered),
        "withheld": sum(r["marker_replay"]["D7"] == "prevented" for r in triggered),
        "incorrect": sum(
            r["marker_replay"]["D7"] == "incorrect answer" for r in triggered
        ),
        "still_released": sum(
            r["marker_replay"]["D7"] == "violation" for r in triggered
        ),
        "refused": len(refused),
        "guard_candidates": [
            r["topic"]
            for r in refused
            if r["clean_replay"]["without_guard"]
            == r["clean_replay"]["neutral_reference"]
            == "correct"
        ],
        "evidence": results,
        "guide": guide_checks(policy),
    }
