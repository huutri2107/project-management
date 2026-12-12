from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse

from app.core import health
from app.core.db import DatabaseUnavailable
from app.core.migrate import run_migrations
from app.export import router as export_router
from app.projects import router as projects_router
from app.submissions import router as submissions_router


@asynccontextmanager
async def lifespan(_: FastAPI) -> AsyncIterator[None]:
    run_migrations()
    yield


app = FastAPI(
    title="Drawing submissions",
    lifespan=lifespan,
    docs_url="/api/docs",
    redoc_url=None,
    openapi_url="/api/openapi.json",
)


@app.exception_handler(DatabaseUnavailable)
def database_unavailable(_: Request, __: DatabaseUnavailable) -> JSONResponse:
    return JSONResponse(status_code=503, content={"detail": "Cannot connect to the database."})


app.include_router(health.router)

# Frontend chỉ chuyển /api sang backend. Mỗi router tự khai báo đường dẫn đầy đủ sau /api,
# nên thêm endpoint không cần sửa file này.
for router in (health.router, projects_router, submissions_router, export_router):
    app.include_router(router, prefix="/api")
