from fastapi import APIRouter, Response

from app.core.db import check_database

router = APIRouter(tags=["health"])


@router.get("/health")
def health(response: Response) -> dict[str, str]:
    """Trạng thái app và kết nối database."""
    if not check_database():
        response.status_code = 503
        return {"status": "error", "database": "error"}
    return {"status": "ok", "database": "ok"}


@router.get("/health/live")
def live() -> dict[str, str]:
    """Backend đang chạy (không kiểm tra database). Dùng cho healthcheck của Docker."""
    return {"status": "ok"}
