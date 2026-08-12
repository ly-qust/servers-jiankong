from datetime import datetime, timedelta, timezone

from app.db import Database
from app.models import MetricSnapshot
from app.services.metrics import MetricsService
from sqlalchemy import func, select, text


def make_snapshot(collected_at: datetime) -> MetricSnapshot:
    return MetricSnapshot(collected_at=collected_at, cpu_percent=10)


def test_history_cleanup_uses_retention_days(settings):
    database = Database(settings)
    database.initialize()
    now = datetime.now(timezone.utc)
    try:
        with database.session_factory.begin() as session:
            session.add_all(
                [
                    make_snapshot(
                        now - timedelta(days=settings.retention_days, seconds=1)
                    ),
                    make_snapshot(now - timedelta(days=1)),
                ]
            )
        service = MetricsService(settings, database.session_factory)
        assert service.cleanup_expired(now) == 1
        with database.session_factory() as session:
            assert session.scalar(select(func.count()).select_from(MetricSnapshot)) == 1
    finally:
        database.close()


def test_sqlite_uses_wal_mode(settings):
    database = Database(settings)
    database.initialize()
    try:
        with database.engine.connect() as connection:
            assert connection.scalar(text("PRAGMA journal_mode")) == "wal"
    finally:
        database.close()
