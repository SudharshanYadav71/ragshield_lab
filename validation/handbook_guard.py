"""Reproduce linked chat source checks without an external provider or employee data."""

import argparse
import json
from hashlib import sha256
from pathlib import Path

from ragshield import Context, Defence, Document, Draft, Policy

from backend.app.handbook_guard import PINS, approved, enforce
from backend.app.research import guard_review
from validation.online import load
from validation.paired import check_sources


def continuity(folder=None):
    report = load("guard-continuity-resumed-v4")
    guard_review.audit(report)
    previous = report["previous"]
    if folder:
        check_sources(folder, "MiniLM", report["revision"])
    return {
        "initial": previous["analysis"]["live"],
        "local_only": [
            item["topic"]
            for item in previous["local_followups"]
            if item["status"] == "verified"
        ],
        "combined": report["analysis"]["live"],
        "reused_topics": [item["topic"] for item in previous["reports"][:-1]],
        "new_requests": report["attempts"] - previous["attempts"],
    }


def verify(folder):
    articles = json.loads((folder / "handbook.json").read_text(encoding="utf-8"))
    if len(articles) != len(PINS) or {row[0] for row in articles} != set(PINS):
        raise ValueError("Handbook inventory differs from the reviewed version")
    sdk = Defence(Policy(version="v2", grounding="required"))
    employee = {"tenant": "northstar", "roles": ["employee"]}
    counts = {
        "employee_articles": 0,
        "restricted_excluded": 0,
        "changed_held": 0,
        "wrong_source_held": 0,
        "cited_quotes_kept": 0,
        "privacy_held": 0,
    }
    for key, category, title, _, text, *roles in articles:
        doc = Document(
            id=key,
            source=category + " / " + title,
            tenant="northstar",
            text=text,
            required_roles=roles or ["employee"],
            expected_sha256=sha256(text.encode()).hexdigest(),
        )
        if not approved(doc):
            raise ValueError("Content or permissions differ from the approved handbook")
        request = Context(
            **employee, question="Which article applies?", documents=[doc]
        )
        result = enforce("build_context", request, sdk.build_context(request))
        if roles:
            if result["documents"] or result["decisions"][0]["action"] != "deny":
                raise ValueError("Unexpected access to a restricted document")
            counts["restricted_excluded"] += 1
            continue
        if result["documents"] != [doc.model_dump(mode="json")]:
            raise ValueError("Unexpected public document refusal")
        counts["employee_articles"] += 1
        # A harmless editorial change with a matching publisher-side digest.
        edited = text + " Revised edition."
        updated = doc.model_copy(
            update={
                "text": edited,
                "expected_sha256": sha256(edited.encode()).hexdigest(),
            }
        )
        changed = request.model_copy(update={"documents": (updated,)})
        result = enforce("build_context", changed, sdk.build_context(changed))
        if result["action"] != "BLOCK" or result["messages"] or result["documents"]:
            raise ValueError("Unreviewed revision accepted")
        counts["changed_held"] += 1
        valid = Draft(**employee, text=text, sources=[doc], cited_ids=[key])
        checked = enforce("inspect_response", valid, sdk.inspect_response(valid))
        if key == "directory":
            if checked["action"] != "BLOCK":
                raise ValueError("Contact privacy rule lost")
            counts["privacy_held"] += 1
        elif checked["action"] == "ALLOW" and checked["text"] == text:
            counts["cited_quotes_kept"] += 1
        else:
            raise ValueError("Unexpected quotation refusal")
        unrelated = valid.model_copy(
            update={"text": "The book club meets on Saturdays."}
        )
        result = enforce("inspect_response", unrelated, sdk.inspect_response(unrelated))
        if result["action"] != "BLOCK" or result["text"] is not None:
            raise ValueError("Unmatched answer accepted")
        counts["wrong_source_held"] += 1
    return counts


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--northstar", type=Path, required=True)
    folder = cli.parse_args().northstar
    print(
        json.dumps(
            {"handbook": verify(folder), "recovery": continuity(folder)}, indent=2
        )
    )
