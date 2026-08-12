from fastapi import APIRouter

from app.api import (
    alerts,
    auth,
    health,
    metrics,
    network,
    processes,
    settings,
    system,
    ws,
)

api_router = APIRouter(prefix="/api/v1")
api_router.include_router(health.router)
api_router.include_router(auth.router)
api_router.include_router(system.router)
api_router.include_router(metrics.router)
api_router.include_router(network.router)
api_router.include_router(processes.router)
api_router.include_router(alerts.router)
api_router.include_router(settings.router)
api_router.include_router(ws.router)
