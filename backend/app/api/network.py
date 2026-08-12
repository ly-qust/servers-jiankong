from fastapi import APIRouter, HTTPException, status

from app.api.dependencies import Authenticated, Metrics
from app.schemas import NetworkMetrics

router = APIRouter(prefix="/network", tags=["network"])


@router.get("/interfaces", response_model=NetworkMetrics)
def interfaces(_: Authenticated, metrics: Metrics) -> NetworkMetrics:
    value = metrics.current().network
    if value is None:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail={"code": "COLLECTION_FAILED", "message": "网络信息采集失败"},
        )
    return value
