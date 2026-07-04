import time
from fastapi import APIRouter, Request
from app.schemas.health import HealthResponse
from app.core.config import settings

router = APIRouter()

@router.get(
    "/health",
    response_model=HealthResponse,
    summary="Get Service Health",
    description="Returns backend service health status, compiler version, current API version, uptime, and active compiler features.",
)
def get_health(request: Request) -> HealthResponse:
    start_time = getattr(request.app.state, "start_time", None)
    uptime = int(time.time() - start_time) if start_time is not None else 0
    
    return HealthResponse(
        status="healthy",
        compiler_version=settings.COMPILER_VERSION,
        api_version=settings.API_VERSION,
        uptime_seconds=uptime,
        stages=8,
        verification_enabled=True,
        mode="production",
    )
