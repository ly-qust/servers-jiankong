from fastapi import APIRouter, HTTPException, status

from app.api.dependencies import Authenticated, Metrics
from app.schemas import SystemSummary

router = APIRouter(prefix="/system", tags=["system"])


@router.get("/summary", response_model=SystemSummary)
def summary(_: Authenticated, metrics: Metrics) -> SystemSummary:
    value = metrics.current().system
    if value is None:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail={"code": "COLLECTION_FAILED", "message": "系统信息采集失败"},
        )
    return value
