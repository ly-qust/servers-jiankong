from __future__ import annotations

import math
from typing import Literal

from fastapi import APIRouter, HTTPException, Query, status
from sqlalchemy import func, select

from app.api.dependencies import Authenticated, CsrfProtected, DatabaseSession, Metrics
from app.models import AlertEvent, AlertRule
from app.schemas import (
    AlertEventPublic,
    AlertEventsResponse,
    AlertRulePublic,
    AlertRulesResponse,
    AlertRulesUpdateRequest,
)

router = APIRouter(prefix="/alerts", tags=["alerts"])


@router.get("/rules", response_model=AlertRulesResponse)
def rules(_: Authenticated, db: DatabaseSession) -> AlertRulesResponse:
    items = list(db.scalars(select(AlertRule).order_by(AlertRule.id)))
    return AlertRulesResponse(
        rules=[AlertRulePublic.model_validate(item) for item in items]
    )


@router.put("/rules", response_model=AlertRulesResponse)
def update_rules(
    payload: AlertRulesUpdateRequest,
    _: CsrfProtected,
    metrics: Metrics,
    db: DatabaseSession,
) -> AlertRulesResponse:
    try:
        metrics.alerts.update_rules(payload)
    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail={"code": "RULE_NOT_FOUND", "message": str(exc)},
        ) from exc
    items = list(db.scalars(select(AlertRule).order_by(AlertRule.id)))
    return AlertRulesResponse(
        rules=[AlertRulePublic.model_validate(item) for item in items]
    )


@router.get("/events", response_model=AlertEventsResponse)
def events(
    _: Authenticated,
    db: DatabaseSession,
    event_type: Literal["triggered", "recovered"] | None = Query(default=None),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=50, ge=1, le=200),
) -> AlertEventsResponse:
    criteria = []
    if event_type is not None:
        criteria.append(AlertEvent.event_type == event_type)
    total = int(
        db.scalar(select(func.count()).select_from(AlertEvent).where(*criteria)) or 0
    )
    items = list(
        db.scalars(
            select(AlertEvent)
            .where(*criteria)
            .order_by(AlertEvent.occurred_at.desc(), AlertEvent.id.desc())
            .offset((page - 1) * page_size)
            .limit(page_size)
        )
    )
    return AlertEventsResponse(
        page=page,
        page_size=page_size,
        total=total,
        pages=max(1, math.ceil(total / page_size)),
        items=[AlertEventPublic.model_validate(item) for item in items],
    )
