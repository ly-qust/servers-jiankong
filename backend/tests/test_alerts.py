from app.db import Database
from app.models import AlertEvent, AlertRule, AlertState
from app.services.alerts import AlertService
from sqlalchemy import func, select


def metrics(cpu_percent: float):
    return {
        "cpu": {
            "usage_percent": cpu_percent,
            "logical_cores": 4,
            "load": {"one": 0.0},
        },
        "memory": {},
        "disks": {"filesystems": []},
    }


def test_alert_requires_three_samples_and_emits_one_recovery(settings):
    database = Database(settings)
    database.initialize()
    try:
        with database.session_factory.begin() as session:
            cpu_rule = session.scalar(
                select(AlertRule).where(AlertRule.metric == "cpu_percent")
            )
            cpu_rule.threshold = 50
            cpu_rule.consecutive_samples = 3

        service = AlertService(database.session_factory)
        service.evaluate(metrics(80))
        service.evaluate(metrics(80))
        with database.session_factory() as session:
            assert session.scalar(select(func.count()).select_from(AlertEvent)) == 0

        service.evaluate(metrics(80))
        service.evaluate(metrics(90))
        with database.session_factory() as session:
            events = list(session.scalars(select(AlertEvent).order_by(AlertEvent.id)))
            state = session.scalar(
                select(AlertState)
                .join(AlertRule)
                .where(AlertRule.metric == "cpu_percent")
            )
            assert [event.event_type for event in events] == ["triggered"]
            assert state.is_active is True

        service.evaluate(metrics(40))
        with database.session_factory() as session:
            events = list(session.scalars(select(AlertEvent).order_by(AlertEvent.id)))
            assert [event.event_type for event in events] == [
                "triggered",
                "recovered",
            ]
    finally:
        database.close()
