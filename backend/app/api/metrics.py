from typing import Literal

from fastapi import APIRouter, Query

from app.api.dependencies import Authenticated, Metrics
from app.schemas import HistoryResponse, MetricsCurrentResponse

router = APIRouter(prefix="/metrics", tags=["metrics"])


@router.get("/current", response_model=MetricsCurrentResponse)
def current(_: Authenticated, metrics: Metrics) -> MetricsCurrentResponse:
    return metrics.current()


@router.get("/history", response_model=HistoryResponse)
def history(
    _: Authenticated,
    metrics: Metrics,
    range_name: Literal["1h", "6h", "24h", "7d"] = Query(default="1h", alias="range"),
) -> HistoryResponse:
    return metrics.history(range_name)
