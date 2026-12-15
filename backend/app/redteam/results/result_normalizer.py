from pydantic import BaseModel, Field

from ..models import Case, Observation, Replay, Sample, Settings, Trace, uid


class Response(BaseModel):
    metadata: dict | None = None
    error: str | None = None


class Row(BaseModel):
    vars: dict
    response: Response | None = None
    error: str | None = None
    latencyMs: float | None = Field(
        None, ge=0, le=86400000, strict=True, allow_inf_nan=False
    )
    failureReason: int | None = None


class Rows(BaseModel):
    results: list[Row] = Field(min_length=1, max_length=500)


class Export(BaseModel):
    settings: Settings
    results: Rows


def normalize(row):
    case = Case.model_validate(row.vars["ragshield_case"])
    response = row.response or Response()
    data = (response.metadata or {}).get("ragshield", {})
    # Assertion failures may carry an error string too. Never infer a
    # security violation from an arbitrary Promptfoo assertion.
    failed = (
        response.error
        or row.failureReason == 2
        or (row.error and row.failureReason != 1)
    )
    obs = (
        Observation(trace=Trace(id=uid()))
        if failed and not data
        else Observation.model_validate(data)
    )
    if failed:
        obs = obs.model_copy(update={"error": True})
    if row.latencyMs is not None:
        obs = Observation.model_validate(
            {**obs.model_dump(), "elapsed_ms": row.latencyMs}
        )
    return Sample(case=case, observation=obs)


def import_export(payload: Export):
    return Replay(
        settings=payload.settings.model_copy(update={"strategy": "promptfoo"}),
        samples=tuple(normalize(r) for r in payload.results.results),
    )
