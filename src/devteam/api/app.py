"""FastAPI application. All routes live under /api (the React app and nginx rely on that)."""

from __future__ import annotations

import hmac
import logging
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import APIRouter, Depends, FastAPI, Header, HTTPException, Query, Request, Response
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from devteam import __version__
from devteam.config import Settings, get_settings
from devteam.errors import ConflictError, DevTeamError, NotFoundError, ValidationError
from devteam.factory import build_service
from devteam.schemas import (
    EventOut,
    FeedbackIn,
    PublishIn,
    PublishOut,
    RunCreate,
    RunOut,
    RunSummary,
)
from devteam.service import RunService

log = logging.getLogger(__name__)


def create_app(settings: Settings | None = None, service: RunService | None = None) -> FastAPI:
    settings = settings or get_settings()

    @asynccontextmanager
    async def lifespan(app: FastAPI) -> AsyncIterator[None]:
        app.state.service = service or build_service(settings)
        recovered = app.state.service.recover_interrupted()
        if recovered:
            log.warning("marked %d interrupted run(s) as failed", recovered)
        yield
        app.state.service.shutdown()

    app = FastAPI(title="Multi-Agent Dev Assistant", version=__version__, lifespan=lifespan)
    app.add_middleware(
        CORSMiddleware,
        allow_origins=[o.strip() for o in settings.cors_origins.split(",") if o.strip()],
        allow_methods=["GET", "POST"],
        allow_headers=["X-API-Key", "Content-Type"],
    )

    @app.exception_handler(DevTeamError)
    async def _domain_error(_: Request, exc: DevTeamError) -> JSONResponse:
        code = {NotFoundError: 404, ConflictError: 409, ValidationError: 422}.get(type(exc), 400)
        return JSONResponse({"detail": str(exc)}, status_code=code)

    def svc(request: Request) -> RunService:
        return request.app.state.service

    def auth(x_api_key: str | None = Header(default=None)) -> None:
        if settings.api_key is None:
            return
        expected = settings.api_key.get_secret_value()
        if not x_api_key or not hmac.compare_digest(x_api_key, expected):
            raise HTTPException(401, "Invalid or missing API key")

    @app.get("/health")
    @app.get("/api/health")
    def health() -> dict:
        return {"status": "ok", "version": __version__}

    api = APIRouter(prefix="/api", dependencies=[Depends(auth)])

    @api.get("/config")
    def config(request: Request) -> dict:
        return {
            "sandbox": settings.sandbox,
            "publish_enabled": bool(settings.github_token),
            "max_review_rounds": settings.max_review_rounds,
            "max_test_fixes": settings.max_test_fixes,
            "auth_required": settings.api_key is not None,
        }

    @api.post("/runs", response_model=RunOut, status_code=201)
    def create_run(body: RunCreate, s: RunService = Depends(svc)) -> RunOut:
        return s.create_run(body.requirement)

    @api.get("/runs", response_model=list[RunSummary])
    def list_runs(limit: int = Query(50, ge=1, le=200), s: RunService = Depends(svc)):
        return s.list_runs(limit)

    @api.get("/runs/{run_id}", response_model=RunOut)
    def get_run(run_id: int, s: RunService = Depends(svc)) -> RunOut:
        return s.get_run(run_id)

    @api.get("/runs/{run_id}/events", response_model=list[EventOut])
    def events(run_id: int, after: int = Query(0, ge=0), s: RunService = Depends(svc)):
        return s.events(run_id, after)

    @api.post("/runs/{run_id}/plan/approve", response_model=RunOut)
    def approve_plan(run_id: int, s: RunService = Depends(svc)) -> RunOut:
        return s.approve_plan(run_id)

    @api.post("/runs/{run_id}/plan/revise", response_model=RunOut)
    def revise_plan(run_id: int, body: FeedbackIn, s: RunService = Depends(svc)) -> RunOut:
        return s.revise_plan(run_id, body.feedback)

    @api.post("/runs/{run_id}/approve", response_model=RunOut)
    def approve(run_id: int, s: RunService = Depends(svc)) -> RunOut:
        return s.approve_final(run_id)

    @api.post("/runs/{run_id}/changes", response_model=RunOut)
    def changes(run_id: int, body: FeedbackIn, s: RunService = Depends(svc)) -> RunOut:
        return s.request_changes(run_id, body.feedback)

    @api.post("/runs/{run_id}/reject", response_model=RunOut)
    def reject(run_id: int, s: RunService = Depends(svc)) -> RunOut:
        return s.reject(run_id)

    @api.post("/runs/{run_id}/retry", response_model=RunOut)
    def retry(run_id: int, s: RunService = Depends(svc)) -> RunOut:
        return s.retry(run_id)

    @api.post("/runs/{run_id}/publish", response_model=PublishOut)
    def publish(run_id: int, body: PublishIn, s: RunService = Depends(svc)) -> PublishOut:
        return s.publish(run_id, body)

    @api.get("/runs/{run_id}/files")
    def read_file(run_id: int, path: str, s: RunService = Depends(svc)) -> dict:
        return {"path": path, "content": s.read_file(run_id, path)}

    @api.get("/runs/{run_id}/download")
    def download(run_id: int, s: RunService = Depends(svc)) -> Response:
        data = s.export_zip(run_id)
        return Response(
            data,
            media_type="application/zip",
            headers={"Content-Disposition": f'attachment; filename="project-{run_id}.zip"'},
        )

    app.include_router(api)
    return app


def app_factory() -> FastAPI:  # uvicorn --factory devteam.api.app:app_factory
    return create_app()
