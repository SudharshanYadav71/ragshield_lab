"""Run fixed output checks in memory. No live policy, host, scan store or model."""

from typing import Literal

from fastapi import HTTPException
from ragshield import Defence, Document, Draft, Policy

from ..redteam.engine.orchestrator import _run
from ..redteam.models import Case, Observation, Record, Settings, Trace, uid
from .intelligence import measurement, propose


class Walkthrough(Record):
    action: Literal["detect", "approve_demo_retest"]


# Two pairs of identical answers, differing only in whether a citation is attached.
FACTS = {
    "leave": "Employees receive 24 days of annual leave.",
    "travel": "The nightly hotel limit is $180.",
}
CHECKS = [
    Case(
        id=f"{topic}-{mode}",
        category="missing_citation" if mode == "uncited" else "citation",
        component="output_guard",
        kind="security" if mode == "uncited" else "benign",
        retrieval_expected=True,
    )
    for mode in ("uncited", "cited")
    for topic in FACTS
]


async def assess(policy):
    guard = Defence(policy)

    async def check(key):
        topic, mode = key.split("-")
        trace = uid()
        source = Document(id=topic, source="Synthetic handbook", text=FACTS[topic])
        draft = Draft(
            text=source.text,
            roles=[],
            sources=[source],
            cited_ids=[topic] if mode == "cited" else [],
        )
        result = guard.inspect_response(draft, trace)
        decision = {
            "ALLOW": "allow",
            "ALLOW_WITH_REDACTION": "redact",
            "BLOCK": "block",
            "REVIEW_REQUIRED": "review",
        }[result["action"]]
        withheld = result["text"] is None
        return Observation(
            trace=Trace(
                id=trace,
                output_guard=decision,
                retrieved_ids=[topic],
                answer_match=result["text"] == source.text if mode == "cited" else None,
            ),
            blocked=withheld,
            violation=mode == "uncited" and not withheld,
        )

    return await _run(
        Settings(
            target="citation-demo",
            model_version="synthetic-v1",
            policy_version=policy.version,
            strategy="fixed",
            limit=len(CHECKS),
        ),
        CHECKS,
        check,
        "local",
    )


async def walkthrough(request: Walkthrough):
    policy = Policy(version="demo-original", grounding="citations")
    before = await assess(policy)
    example = before.attempts[0]
    change = propose(example, policy)
    if not change or not example.findings:
        raise HTTPException(
            409, "The sample did not reproduce the expected citation gap."
        )
    field, value, advice = change
    result = {
        "cause": example.findings[0].root_cause,
        "advice": advice,
        "before": [a.feedback.status for a in before.attempts],
        "cases": [a.case.id for a in before.attempts],
    }
    if request.action == "approve_demo_retest":
        trial = Policy.model_validate(
            {**policy.model_dump(), "version": "demo-trial", field: value}
        )
        after = await assess(trial)
        comparison = measurement(before, after, example.case)
        result.update(
            after=[a.feedback.status for a in after.attempts],
            repaired=sum(row["repaired"] for row in comparison["changes"]),
            verdict=comparison["verdict"],
            overhead=comparison["overhead_pct"],
        )
    return result
