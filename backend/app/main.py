from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import Depends, FastAPI, HTTPException, Request
from fastapi.exceptions import RequestValidationError
from fastapi.exception_handlers import request_validation_exception_handler
from fastapi.responses import FileResponse, JSONResponse

from app.core import accounts, health, teams_chat
from app.core.config import get_settings
from app.core.db import DatabaseUnavailable, workspace
from app.core.migrate import run_migrations
from app.export import router as export_router
from app.projects import (
    backfill_drawing_sections,
    backfill_project_created_at,
    router as projects_router,
)
from app.submissions import router as submissions_router


@asynccontextmanager
async def lifespan(_: FastAPI) -> AsyncIterator[None]:
    accounts.initialize_accounts()
    run_migrations()
    owner = workspace.set("public")
    try:
        backfill_project_created_at()
        backfill_drawing_sections()
    finally:
        workspace.reset(owner)
    yield


def _mount_frontend(application: FastAPI) -> None:
    """Phục vụ frontend đã build cùng tiến trình backend khi cấu hình STATIC_DIR."""
    static_dir = get_settings().static_dir
    if static_dir is None or not (static_dir / "index.html").is_file():
        return

    resolved_root = static_dir.resolve()
    index_file = resolved_root / "index.html"

    @application.get("/{full_path:path}", include_in_schema=False)
    def serve_spa(full_path: str) -> FileResponse:
        if full_path == "api" or full_path.startswith("api/"):
            raise HTTPException(status_code=404, detail="Not Found")
        if full_path:
            candidate = (resolved_root / full_path).resolve()
            if candidate.is_relative_to(resolved_root) and candidate.is_file():
                return FileResponse(candidate)
        return FileResponse(index_file)


def create_app() -> FastAPI:
    application = FastAPI(
        title="Drawing submissions",
        lifespan=lifespan,
        docs_url="/api/docs",
        redoc_url=None,
        openapi_url="/api/openapi.json",
    )

    @application.exception_handler(DatabaseUnavailable)
    def database_unavailable(_: Request, __: DatabaseUnavailable) -> JSONResponse:
        return JSONResponse(status_code=503, content={"detail": "Cannot connect to the database."})

    application.include_router(health.router)

    @application.middleware("http")
    async def protect_requests(request: Request, call_next):
        if request.url.path.startswith("/api/") and request.method not in {"GET", "HEAD", "OPTIONS"}:
            if request.headers.get("x-workspace-request") != "1":
                return JSONResponse({"detail": "Invalid request."}, status_code=403)
        response = await call_next(request)
        if request.url.path.startswith("/api/"):
            response.headers["Cache-Control"] = "private, no-store"
        return response

    @application.exception_handler(RequestValidationError)
    async def validation_error(request: Request, exc: RequestValidationError):
        if request.url.path.endswith("/teams-chat"):
            return JSONResponse({"detail": "Check the chat name and Teams workflow URL."}, status_code=422)
        if request.url.path.startswith("/api/auth/"):
            return JSONResponse({"detail": "Check your username and password requirements."}, status_code=422)
        return await request_validation_exception_handler(request, exc)

    for router in (health.router, accounts.router):
        application.include_router(router, prefix="/api")
    for router in (projects_router, submissions_router, export_router, teams_chat.router):
        application.include_router(router, prefix="/api", dependencies=[Depends(accounts.enter_workspace)])

    _mount_frontend(application)
    return application


app = create_app()
