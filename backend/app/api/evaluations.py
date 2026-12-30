"""External aggregate results are audit records, separate from scans and policies."""

import json
from functools import lru_cache
from pathlib import Path

from fastapi import HTTPException, Query
from pydantic import ValidationError
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError

from ..evaluation.external import META, VERSION, Evaluation, Row, analyze, report_text
from ..redteam.engine.scan_manager import events

ACTION = "research.evaluation_imported"


@lru_cache(maxsize=1)
def example():
    source = Path(__file__).with_name("evaluation_example.json")
    return Evaluation(rows=json.loads(source.read_text("utf8")))


def values(panel):
    return sorted(
        tuple(getattr(r, k) for k in Row.model_fields if k not in META)
        for r in panel.rows
    )


def validate(data):
    try:
        panel = Evaluation.model_validate(data)
    except ValidationError as exc:
        error = exc.errors(include_input=False, include_url=False)[0]
        loc = error["loc"]
        prefix = (
            f"Row {loc[1] + 1}. " if len(loc) > 1 and isinstance(loc[1], int) else ""
        )
        if len(loc) > 2 and loc[2] in Row.model_fields:
            prefix += loc[2] + " — "
        detail = (
            error["msg"].removeprefix("Value error, ")
            if error["type"] == "value_error"
            else "Check column names, types and allowed values against the template."
        )
        raise HTTPException(422, prefix + detail) from None
    if panel.rows[0].evidence == "independent" and values(panel) == values(example()):
        raise HTTPException(422, "The example numbers can only be labelled synthetic.")
    return analyze(panel)


def present(result, saved_at=None):
    return {**result, "saved_at": saved_at, "text": report_text(result, saved_at)}


def install(router, store):
    @router.get("/research/evaluations/example")
    def example_report():
        return present(analyze(example()))

    @router.post("/research/evaluations/preview")
    def preview(data: dict):
        return present(validate(data))

    @router.post("/research/evaluations", status_code=201)
    def save(data: dict):
        if set(data) != {"rows", "confirmed", "id"} or data["confirmed"] is not True:
            raise HTTPException(
                422, "Confirm the source and aggregate counts before saving."
            )
        result = validate({"rows": data["rows"]})
        if result["id"] != data["id"]:
            raise HTTPException(409, "The input has changed. Preview it again.")
        info = result["info"]
        key = "/".join(info[k] for k in ("evidence", "reviewer_id", "study_id"))
        try:
            store.log_unique(
                ACTION, key, {k: result[k] for k in ("id", "version", "rows")}
            )
        except IntegrityError:
            raise HTTPException(
                409,
                "This reviewer and study ID already have a saved result for this source. Open it from history or use a new study ID for a revision.",
            ) from None
        return {"id": result["id"]}

    def read_record(record):
        try:
            data = json.loads(store.decode(record.body))
            panel = Evaluation(rows=data["rows"])
            result = analyze(panel)
            if data["version"] != VERSION or data["id"] != result["id"]:
                raise ValueError
            return result
        except (KeyError, TypeError, ValueError):
            raise HTTPException(
                503, "A stored evaluation could not be verified."
            ) from None

    @router.get("/research/evaluations")
    def history(before: int | None = Query(default=None, ge=1, le=2**63 - 1)):
        query = select(events).where(events.c.action == ACTION)
        if before is not None:
            query = query.where(events.c.id < before)
        with store.engine.connect() as db:
            records = db.execute(query.order_by(events.c.id.desc()).limit(26)).all()
        items = []
        for record in records[:25]:
            result = read_record(record)
            items.append(
                {
                    "event": record.id,
                    "saved_at": record.time,
                    "id": result["id"],
                    **result["info"],
                }
            )
        return {
            "items": items,
            "next": items[-1]["event"] if len(records) > 25 else None,
        }

    @router.get("/research/evaluations/{event_id}")
    def detail(event_id: int):
        if not 0 < event_id < 2**63:
            raise HTTPException(404, "Unknown evaluation")
        with store.engine.connect() as db:
            record = db.execute(
                select(events).where(events.c.action == ACTION, events.c.id == event_id)
            ).first()
        if not record:
            raise HTTPException(404, "Unknown evaluation")
        return present(read_record(record), record.time)
