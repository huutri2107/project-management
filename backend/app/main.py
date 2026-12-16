from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse, JSONResponse

from app.core import health
from app.core.config import get_settings
from app.core.db import DatabaseUnavailable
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
    run_migrations()
    backfill_project_created_at()
    backfill_drawing_sections()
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

    # Frontend chỉ chuyển /api sang backend. Mỗi router tự khai báo đường dẫn đầy đủ sau /api,
    # nên thêm endpoint không cần sửa file này.
    for router in (health.router, projects_router, submissions_router, export_router):
        application.include_router(router, prefix="/api")

    _mount_frontend(application)
    return application


app = create_app()
