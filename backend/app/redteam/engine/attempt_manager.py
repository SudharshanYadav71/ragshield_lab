import asyncio
from collections.abc import Awaitable, Callable
from time import perf_counter

from ..feedback.explain import explain
from ..feedback.feedback_analyzer import analyze
from ..models import Attempt, Observation, Trace, uid

Runner = Callable[[str], Awaitable[Observation]]


async def execute(case, number, reason, settings, runner: Runner, *, measure):
    started = perf_counter()
    failure = None
    try:
        async with asyncio.timeout(settings.timeout_seconds) as timer:
            obs = Observation.model_validate(await runner(case.id))
        if timer.expired() or perf_counter() - started > settings.timeout_seconds:
            raise TimeoutError
    except TimeoutError:
        failure = "The approved check exceeded its time limit."
        obs = Observation(trace=Trace(id=uid()), error=True)
    except Exception:  # noqa: BLE001 - isolate failures across the host callback boundary
        # Exceptions can include customer data. Cancellation still propagates.
        obs = Observation(trace=Trace(id=uid()), error=True)
        failure = "The host callback failed or returned invalid evidence."
    if obs.elapsed_ms is None and measure:
        obs = obs.model_copy(update={"elapsed_ms": (perf_counter() - started) * 1000})
    outcome, findings = analyze(case, obs, settings.policy_version)
    return Attempt(
        number=number,
        case=case,
        observation=obs,
        outcome=outcome,
        selection_reason=reason,
        findings=findings,
        feedback=explain(case, obs, outcome, findings, failure),
    )
