from ...evaluation.metrics import summarize
from ..models import Case, Replay, Scan, Settings
from ..strategies import fixed_strategy, promptfoo_strategy, ragshield_adaptive
from .attempt_manager import Runner, execute

STRATEGIES = {
    "fixed": fixed_strategy,
    "adaptive": ragshield_adaptive,
    "promptfoo": promptfoo_strategy,
}


async def run(
    settings: Settings,
    catalog: list[Case],
    runner: Runner,
    *,
    progress=None,
    selector=None,
) -> Scan:
    """The host binds runner to one authorized target and its approved case IDs."""
    return await _run(
        settings, catalog, runner, "registered", progress=progress, selector=selector
    )


async def _run(settings, catalog, runner, origin, *, progress=None, selector=None):
    pending = list(catalog)
    if not 1 <= len(pending) <= 500 or len({c.id for c in pending}) != len(pending):
        raise ValueError("Expected 1 to 500 distinct case IDs")
    choose = STRATEGIES[settings.strategy].select
    history = []
    stop = "exhausted"
    while pending:
        if len(history) >= settings.limit:
            stop = "limit"
            break
        parent = None
        if selector:
            case, parent, reason = selector(tuple(pending), tuple(history))
            if parent is not None and (
                not history or parent != history[-1].number or case.kind != "benign"
            ):
                raise ValueError("Invalid benign follow-up")
        else:
            case, reason = choose(pending, history)
        pending.remove(case)
        attempt = await execute(
            case,
            len(history) + 1,
            reason,
            settings,
            runner,
            measure=origin in ("registered", "local"),
        )
        if parent is not None:
            attempt = attempt.model_copy(update={"follow_up_to": parent})
        history.append(attempt)
        if progress:
            progress(len(history), len(catalog))
        if settings.stop_on_finding and attempt.findings:
            stop = "finding"
            break
    return Scan(
        origin=origin,
        settings=settings,
        attempts=tuple(history),
        stop_reason=stop,
        metrics=summarize(history, remaining=pending),
    )


async def replay(request: Replay, *, origin="replay"):
    observations = {s.case.id: s.observation for s in request.samples}

    async def lookup(case_id):
        return observations[case_id]

    return await _run(
        request.settings, [s.case for s in request.samples], lookup, origin
    )
