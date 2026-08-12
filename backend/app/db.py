from __future__ import annotations

from collections.abc import Generator
from pathlib import Path

from sqlalchemy import create_engine, event, select
from sqlalchemy.engine import make_url
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import StaticPool

from app.config import Settings
from app.models import AlertRule, AlertState, AppSetting, Base

DEFAULT_ALERT_RULES = (
    {"metric": "cpu_percent", "name": "CPU 使用率", "threshold": 85.0},
    {"metric": "memory_percent", "name": "内存使用率", "threshold": 85.0},
    {"metric": "disk_percent", "name": "磁盘使用率", "threshold": 90.0},
    {
        "metric": "load_per_cpu",
        "name": "每核心 1 分钟负载",
        "threshold": 1.0,
    },
)


class Database:
    def __init__(self, settings: Settings):
        self.settings = settings
        url = make_url(settings.database_url)
        if url.drivername != "sqlite":
            raise ValueError("Only SQLite database URLs are supported")

        database = url.database
        if database and database != ":memory:":
            Path(database).expanduser().resolve().parent.mkdir(
                parents=True, exist_ok=True
            )

        kwargs: dict[str, object] = {
            "connect_args": {"check_same_thread": False, "timeout": 30},
        }
        if database == ":memory:":
            kwargs["poolclass"] = StaticPool
        self.engine = create_engine(settings.database_url, **kwargs)
        event.listen(self.engine, "connect", self._set_sqlite_pragmas)
        self.session_factory = sessionmaker(
            bind=self.engine, class_=Session, expire_on_commit=False
        )

    @staticmethod
    def _set_sqlite_pragmas(
        dbapi_connection: object, connection_record: object
    ) -> None:
        cursor = dbapi_connection.cursor()  # type: ignore[attr-defined]
        try:
            cursor.execute("PRAGMA journal_mode=WAL")
            cursor.execute("PRAGMA synchronous=NORMAL")
            cursor.execute("PRAGMA foreign_keys=ON")
            cursor.execute("PRAGMA busy_timeout=30000")
        finally:
            cursor.close()

    def initialize(self) -> None:
        Base.metadata.create_all(self.engine)
        with self.session_factory.begin() as session:
            existing = set(session.scalars(select(AlertRule.metric)))
            for values in DEFAULT_ALERT_RULES:
                if values["metric"] in existing:
                    continue
                rule = AlertRule(
                    **values,
                    enabled=True,
                    comparison="gt",
                    consecutive_samples=3,
                    severity="warning",
                )
                session.add(rule)
                session.flush()
                session.add(AlertState(rule_id=rule.id))

            defaults = {
                "retention_days": str(self.settings.retention_days),
                "primary_interface": self.settings.primary_interface,
            }
            existing_settings = set(session.scalars(select(AppSetting.key)))
            for key, value in defaults.items():
                if key not in existing_settings:
                    session.add(AppSetting(key=key, value=value))

    def session(self) -> Generator[Session, None, None]:
        with self.session_factory() as session:
            yield session

    def close(self) -> None:
        self.engine.dispose()
