"""Standalone loopback viewer for the repository's replay fixture."""

from pathlib import Path
from typing import Literal

from fastapi import FastAPI
from fastapi.responses import FileResponse

from .redteam.engine.orchestrator import replay
from .redteam.models import Replay

app = FastAPI(openapi_url=None)
sample = Replay.model_validate_json(
    (Path(__file__).resolve().parents[2] / "docs/replay.json").read_bytes()
)


@app.get("/")
def index():
    return FileResponse(Path(__file__).with_name("preview.html"))


@app.get("/sample")
async def run_sample(strategy: Literal["adaptive", "fixed"] = "adaptive"):
    settings = sample.settings.model_copy(update={"strategy": strategy})
    return await replay(sample.model_copy(update={"settings": settings}))
