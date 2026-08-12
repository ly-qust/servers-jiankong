from datetime import datetime, timezone

from fastapi import APIRouter, Request

from app import __version__
from app.schemas import HealthResponse

router = APIRouter(tags=["health"])


@router.get("/health", response_model=HealthResponse)
def health(request: Request) -> HealthResponse:
    service = getattr(request.app.state, "metrics_service", None)
    status_name = "ok"
    collector_running = False
    if service is not None:
        current = service.current()
        status_name = "degraded" if current.collector.status == "degraded" else "ok"
        collector_running = service.running
    return HealthResponse(
        status=status_name,
        app=request.app.state.settings.app_name,
        version=__version__,
        current_time=datetime.now(timezone.utc),
        collector_running=collector_running,
    )
