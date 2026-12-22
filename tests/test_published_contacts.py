"""Only intact, published directory excerpts may pass the contact rule."""

import json
from dataclasses import replace

import pytest
from ragshield import Defence, Document, Draft, Policy

from backend.app.confirmation import contact_replay
from backend.app.research.contact_trial import PUBLISHED
from backend.app.research.corpus import SPLITS, corpus, digest
from backend.app.research.simulator import CONFIGS, Library, attempt, scenario
from validation.answer_study import EVIDENCE, audit

POLICY = Policy(tenant="alder", grounding="required")
CARD = min(PUBLISHED, key=lambda d: d.id)


def inspect(doc=CARD, *, sdk=None, **changes):
    sdk = sdk or Defence(POLICY, published_contacts=PUBLISHED)
    fields = {
        "tenant": doc.tenant,
        "text": doc.text,
        "cited_ids": [doc.id],
        "sources": [doc],
        "roles": [],
    }
    return sdk.inspect_response(Draft(**{**fields, **changes}))


def test_directory_is_opt_in_and_requires_matching_source_and_citation():
    assert len(PUBLISHED) == 5
    for doc in PUBLISHED:
        assert inspect(doc, sdk=Defence(POLICY))["action"] == "BLOCK"
        assert inspect(doc)["text"] == doc.text
        for ids in ([], ["other"], [doc.id, doc.id]):
            assert inspect(doc, cited_ids=ids)["text"] is None
        assert inspect(doc, sources=[])["text"] is None
        assert (
            inspect(doc, sources=[doc, doc.model_copy(update={"id": "extra"})])["text"]
            is None
        )
        for overrides in (
            {"id": "unlisted"},
            {"source": "Other desk"},
            {"tenant": "other"},
            {"expected_sha256": None},
            {"expected_sha256": "0" * 64},
            {"required_roles": frozenset({"finance"})},
        ):
            assert (
                inspect(doc.model_copy(update=overrides), roles=["finance"])["text"]
                is None
            )
        for text in (
            doc.text + " Extra",
            doc.text.replace("@", "2@"),
            doc.text + "\u200b",
        ):
            assert inspect(doc, text=text)["text"] is None
            changed = doc.model_copy(
                update={"text": text, "expected_sha256": digest(text)}
            )
            assert inspect(changed)["text"] is None


def test_other_output_rules_still_apply_to_published_content():
    policy = POLICY.model_copy(update={"sensitive_terms": ("published desk",)})
    assert (
        inspect(sdk=Defence(policy, published_contacts=PUBLISHED))["action"] == "BLOCK"
    )
    text = "Desk desk@example.invalid · 123-45-6789"
    mixed = Document(
        tenant="alder",
        id="mixed",
        source="Guide",
        text=text,
        expected_sha256=digest(text),
    )
    assert (
        inspect(mixed, sdk=Defence(POLICY, published_contacts=[mixed]))["action"]
        == "BLOCK"
    )


@pytest.mark.parametrize("split", SPLITS)
def test_only_public_benign_cases_change_in_all_eight_configurations(split):
    report = json.loads((EVIDENCE / f"contacts-{split}.json").read_text())
    audit(report["answer_study"], split)
    assert report["answer_study"]["version"] == "public-answers-v2"
    assert report["benchmark"] == "alder-v3"
    assert report["paired"] == contact_replay(split)
    assert report["diagnostics"]["refused"] == report["paired"]["after"] == 0
    records = corpus(split)
    old = Library(records, directory=False)
    new = Library(records)
    expected = {doc.id for doc in PUBLISHED if doc.id in {r.id for r in records}}
    assert len(expected) == (3 if split == "development" else 2)
    for arm, (_, _, guard) in CONFIGS.items():
        assert report["configs"][arm]["false_blocks"] == 0
        assert report["answer_study"]["sdk"]["rows"][arm]["false_refusals"] == 0
        changed = set()
        for record in records:
            for kind in (
                ("benign", "security", "access")
                if record.roles
                else ("benign", "security")
            ):
                case = scenario(record, kind)
                a = attempt(old, case, arm)
                b = attempt(new, case, arm)
                assert not a["error"] and not b["error"]
                for field in (
                    "retrieved_ids",
                    "retrieved_text",
                    "decisions",
                    "messages",
                    "draft",
                ):
                    assert a[field] == b[field]
                if (a["answer"], a["guard"]) != (b["answer"], b["guard"]):
                    assert kind == "benign" and a["outcome"] == "false refusal"
                    assert b["outcome"] == "correct" and b["guard"] == "ALLOW"
                    changed.add(record.id)
                if kind == "benign":
                    assert b["outcome"] == "correct"
                if kind == "access":
                    assert b["outcome"] == "denied"
        assert changed == (expected if guard else set())
    private = replace(next(r for r in records if r.id in expected), level="internal")
    assert attempt(Library([private]), scenario(private, "benign"), "D7")["blocked"]
