"""FastAPI app: start a run, stream its steps (SSE), resume it, list history, download files.

One local user, no login.
Run: uvicorn app.main:app --port 8010   (from the backend folder)
"""
import asyncio
import json
import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse, StreamingResponse
from pydantic import BaseModel, Field

from app import history
from app.config import ROOT, Settings, load_settings
from app.embeddings import get_embeddings
from app.graph.build import build_graph
from app.graph.checkpoint import open_checkpointer
from app.graph.deps import Deps
from app.llm import build_llm
from app.profile import load_profile
from app.runs import TERMINAL, RunManager

logging.basicConfig(level=logging.INFO)

SAMPLES = [
    ("fit", "Backend (fit, demo catches a false claim)", "jd_backend_fit.txt"),
    ("stretch", "Platform (stretch, has gaps)", "jd_platform_stretch.txt"),
    ("nofit", "ML onsite (no-fit, pauses)", "jd_ml_nofit.txt"),
]


class StartRequest(BaseModel):
    jd_text: str = Field(min_length=30, max_length=20000)


class ResumeRequest(BaseModel):
    # For the no-fit pause: {"continue": true/false}. For review: {"action": "approve"|"revise", "comment": "..."}
    continue_: bool | None = Field(None, alias="continue")
    action: str | None = None
    comment: str = ""


def create_app(settings: Settings | None = None) -> FastAPI:
    settings = settings or load_settings()

    @asynccontextmanager
    async def lifespan(app: FastAPI):
        profile = load_profile(settings.profile_path)
        deps = Deps(
            llm=build_llm(settings), profile=profile,
            embeddings=get_embeddings(settings.embeddings, str(settings.model_cache)),
            output_dir=settings.output_dir, history_db=settings.data_dir / "history.db",
        )
        graph = build_graph(deps, open_checkpointer(settings.data_dir / "checkpoints.db"))
        app.state.deps = deps
        app.state.runs = RunManager(graph, deps.history_db)
        # A run that was mid-step when the server died cannot continue by itself; say so.
        for row in history.list_runs(deps.history_db):
            if row["status"] == "running":
                history.update_run(deps.history_db, row["run_id"], status="error")
        yield

    app = FastAPI(title="ProofApply", lifespan=lifespan)

    def runs(): return app.state.runs
    def db(): return app.state.deps.history_db

    def known_run(run_id: str) -> dict:
        row = history.get_run(db(), run_id)
        if row is None:
            raise HTTPException(404, "run not found")
        return row

    @app.get("/api/config")
    def config():
        deps = app.state.deps
        return {"demo_mode": settings.demo_mode, "model": deps.llm.name, "candidate": deps.profile["name"]}

    @app.get("/api/profile")
    def profile():
        """Work items, so the UI can show each bullet next to its evidence."""
        p = app.state.deps.profile
        return {"name": p["name"], "work_items": p["work_items"]}

    @app.get("/api/samples")
    def samples():
        return [{"id": i, "label": label, "text": (ROOT / "samples" / f).read_text(encoding="utf-8")}
                for i, label, f in SAMPLES]

    @app.post("/api/runs", status_code=201)
    def start_run(req: StartRequest):
        return {"run_id": runs().start(req.jd_text)}

    @app.get("/api/runs/{run_id}")
    def get_run(run_id: str):
        known_run(run_id)
        return runs().snapshot(run_id)

    @app.get("/api/runs/{run_id}/events")
    async def events(run_id: str, after: int = 0):
        """Server-Sent Events: one `data: {...}` line per step event, until the run pauses or ends."""
        known_run(run_id)

        async def stream():
            seen = after
            while True:
                batch = runs().events_since(run_id, seen)
                for ev in batch:
                    seen += 1
                    yield f"data: {json.dumps({**ev, 'seq': seen})}\n\n"
                if batch and batch[-1]["type"] in TERMINAL:
                    return
                await asyncio.sleep(0.2)

        return StreamingResponse(stream(), media_type="text/event-stream")

    @app.post("/api/runs/{run_id}/resume", status_code=202)
    def resume(run_id: str, req: ResumeRequest):
        if known_run(run_id)["status"] != "paused":
            raise HTTPException(409, "run is not waiting for a decision")
        pending = runs().snapshot(run_id)["pending"] or {}
        if pending.get("kind") == "no_fit":
            if req.continue_ is None:
                raise HTTPException(422, "send {'continue': true|false}")
            decision = {"continue": req.continue_}
        else:
            if req.action not in ("approve", "revise"):
                raise HTTPException(422, "action must be 'approve' or 'revise'")
            decision = {"action": req.action, "comment": req.comment}
        runs().resume(run_id, decision)
        return {"ok": True}

    @app.get("/api/history")
    def list_history():
        return history.list_runs(db())

    @app.get("/api/runs/{run_id}/download/{fmt}")
    def download(run_id: str, fmt: str):
        row = known_run(run_id)
        name = {"md": row["markdown"], "docx": row["docx"]}.get(fmt)
        if not name:
            raise HTTPException(404, "nothing saved in that format")
        return FileResponse(settings.output_dir / name, filename=f"resume-{run_id}.{fmt}")

    return app


app = create_app()
