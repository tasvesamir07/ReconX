"""Health check endpoints."""

from fastapi import APIRouter

router = APIRouter(tags=["health"])


@router.get("/health")
async def health_check() -> dict[str, str]:
    """Liveness probe for Render Free web plane."""
    return {"status": "ok", "service": "reconx-api"}
