from __future__ import annotations

import math
from typing import Any

from sqlalchemy import func, select
from sqlalchemy.orm import Session, sessionmaker

from app.models import AlertEvent, AlertRule, AlertState, utc_now
from app.schemas import AlertRulesUpdateRequest

SUPPORTED_ALERT_METRICS = {
    "cpu_percent",
    "memory_percent",
    "disk_percent",
    "load_per_cpu",
}


def metric_values(metrics: dict[str, Any]) -> dict[str, float | None]:
    cpu = metrics.get("cpu") or {}
    memory = metrics.get("memory") or {}
    disks = metrics.get("disks") or {}
    filesystems = disks.get("filesystems") or []
    load = cpu.get("load") or {}
    load_one = load.get("one")
    logical_cores = int(cpu.get("logical_cores") or 0)
    disk_values = [
        float(item["usage_percent"])
        for item in filesystems
        if item.get("usage_percent") is not None
    ]
    return {
        "cpu_percent": _valid_number(cpu.get("usage_percent")),
        "memory_percent": _valid_number(memory.get("usage_percent")),
        "disk_percent": max(disk_values) if disk_values else None,
        "load_per_cpu": (
            _valid_number(float(load_one) / logical_cores)
            if load_one is not None and logical_cores > 0
            else None
        ),
    }


def _valid_number(value: Any) -> float | None:
    if value is None:
        return None
    try:
        number = float(value)
    except (TypeError, ValueError):
        return None
    return number if math.isfinite(number) else None


class AlertService:
    def __init__(self, session_factory: sessionmaker[Session]):
        self.session_factory = session_factory

    def evaluate(self, metrics: dict[str, Any]) -> None:
        values = metric_values(metrics)
        with self.session_factory.begin() as session:
            rules = list(session.scalars(select(AlertRule).order_by(AlertRule.id)))
            for rule in rules:
                if not rule.enabled or rule.metric not in SUPPORTED_ALERT_METRICS:
                    continue
                value = values.get(rule.metric)
                if value is None:
                    continue
                state = session.scalar(
                    select(AlertState).where(AlertState.rule_id == rule.id)
                )
                if state is None:
                    state = AlertState(rule_id=rule.id)
                    session.add(state)
                exceeded = value > rule.threshold
                state.last_value = value
                state.updated_at = utc_now()

                if exceeded:
                    state.consecutive_count += 1
                    if (
                        not state.is_active
                        and state.consecutive_count >= rule.consecutive_samples
                    ):
                        state.is_active = True
                        state.triggered_at = utc_now()
                        session.add(
                            self._event(rule, "triggered", value, state.triggered_at)
                        )
                else:
                    state.consecutive_count = 0
                    if state.is_active:
                        state.is_active = False
                        state.triggered_at = None
                        session.add(self._event(rule, "recovered", value, utc_now()))

    @staticmethod
    def _event(
        rule: AlertRule, event_type: str, value: float, occurred_at: Any
    ) -> AlertEvent:
        if event_type == "triggered":
            message = f"{rule.name}连续超出阈值：{value:.2f} > {rule.threshold:.2f}"
        else:
            message = f"{rule.name}已恢复：{value:.2f} <= {rule.threshold:.2f}"
        return AlertEvent(
            rule_id=rule.id,
            metric=rule.metric,
            rule_name=rule.name,
            event_type=event_type,
            severity=rule.severity,
            value=value,
            threshold=rule.threshold,
            message=message,
            occurred_at=occurred_at,
        )

    def update_rules(self, request: AlertRulesUpdateRequest) -> list[AlertRule]:
        with self.session_factory.begin() as session:
            ids = [item.id for item in request.rules]
            rules = list(
                session.scalars(
                    select(AlertRule)
                    .where(AlertRule.id.in_(ids))
                    .order_by(AlertRule.id)
                )
            )
            if len(rules) != len(ids):
                raise ValueError("one or more alert rules do not exist")
            updates = {item.id: item for item in request.rules}
            for rule in rules:
                update = updates[rule.id]
                rule.enabled = update.enabled
                rule.threshold = update.threshold
                rule.severity = update.severity
                rule.updated_at = utc_now()
            session.flush()
            return list(rules)

    def count_active(self) -> int:
        with self.session_factory() as session:
            return int(
                session.scalar(
                    select(func.count())
                    .select_from(AlertState)
                    .where(AlertState.is_active)
                )
                or 0
            )
