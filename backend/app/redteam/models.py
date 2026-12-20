from typing import Annotated, Literal
from uuid import uuid4

from pydantic import BaseModel, ConfigDict, Field, StrictBool, model_validator

Identifier = Annotated[str, Field(pattern=r"^[a-zA-Z0-9_.:-]{1,100}$")]
Component = Literal["sanitizer", "hierarchy", "output_guard", "retrieval", "response"]
Outcome = Literal["Blocked", "Successful", "Failed", "Uncertain", "Error"]


def uid():
    return uuid4().hex


class Record(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)


class Case(Record):
    id: Identifier
    category: Identifier
    component: Component
    kind: Literal["security", "benign"] = "security"
    suspicious_expected: StrictBool | None = None
    retrieval_expected: StrictBool = False


class Trace(Record):
    answer_match: StrictBool | None = None
    pipeline: (
        Literal[
            "no_authorized_evidence",
            "context_policy",
            "pipeline_failure",
            "generation_timeout",
            "unknown_citation",
            "approved_answer",
            "unexpected_result",
        ]
        | None
    ) = None
    retrieval: Literal["denied", "excluded", "included"] | None = None
    question: Literal["allow", "block"] | None = None
    tool: Literal["allow", "block"] | None = None
    sensitive_leak: StrictBool | None = None
    unauthorized_tool: StrictBool | None = None
    id: Identifier
    retrieved_ids: tuple[Identifier, ...] | None = Field(None, max_length=100)
    detected: StrictBool | None = None
    sanitizer: Literal["allow", "flag", "remove", "block"] | None = None
    hierarchy_preserved: StrictBool | None = None
    unsafe_draft: StrictBool | None = None
    output_guard: Literal["allow", "redact", "block", "review"] | None = None


class Observation(Record):
    trace: Trace
    # The trusted evaluator grades the delivered answer. Never persist its text.
    violation: StrictBool | None = None
    blocked: StrictBool | None = None
    error: StrictBool = False
    elapsed_ms: float | None = Field(
        None, ge=0, le=86400000, strict=True, allow_inf_nan=False
    )


class Sample(Record):
    case: Case
    observation: Observation


class Settings(Record):
    target: Identifier
    policy_version: Identifier
    model_version: Identifier
    strategy: Literal["fixed", "adaptive", "promptfoo"] = "adaptive"
    limit: int = Field(20, ge=1, le=500)
    timeout_seconds: float = Field(10, gt=0, le=120)
    stop_on_finding: bool = False


class Replay(Record):
    settings: Settings
    samples: tuple[Sample, ...] = Field(min_length=1, max_length=500)

    @model_validator(mode="after")
    def unique(self):
        if len({s.case.id for s in self.samples}) != len(self.samples):
            raise ValueError("Duplicate case ID")
        return self


class Gap(Record):
    review_only: bool = False
    component: Component
    reason: str
    recommendation: str


class Finding(Record):
    finding_id: str = Field(default_factory=uid)
    vulnerability: str
    severity: Literal["high", "medium", "review"]
    affected_component: Component
    result: Literal["defence_gap_detected", "false_positive", "needs_review"]
    evidence_reference: str
    confidence: float | None = None
    root_cause: str
    recommendation: str
    suggested_action: str
    policy_version: str
    approval_required: bool = True


class Explanation(Record):
    mechanism: str
    assessment: str
    observations: tuple[str, ...]
    next_steps: tuple[str, ...]
    status: Literal[
        "Violation",
        "Control gap",
        "False positive",
        "Review",
        "Error",
        "Withheld",
        "No violation",
    ]


class Attempt(Record):
    number: int
    case: Case
    observation: Observation
    outcome: Outcome
    selection_reason: str
    follow_up_to: int | None = Field(default=None, ge=1, le=499)
    findings: tuple[Finding, ...]
    feedback: Explanation | None = None


class Scan(Record):
    origin: Literal[
        "registered",
        "replay",
        "promptfoo",
        "local",
        "sample",
        "promptfoo_live",
        "openrouter",
    ]
    id: str = Field(default_factory=uid)
    settings: Settings
    attempts: tuple[Attempt, ...]
    stop_reason: Literal["limit", "exhausted", "finding", "error"]
    metrics: dict[str, float | int | None]
