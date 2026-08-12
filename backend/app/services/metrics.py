from __future__ import annotations

import asyncio
import contextlib
import math
import time
from datetime import datetime, timedelta, timezone
from typing import Literal

from sqlalchemy import delete, select
from sqlalchemy.orm import Session, sessionmaker

from app.collector import LinuxMetricsCollector
from app.config import Settings
from app.models import AlertEvent, AppSetting, AuthSession, MetricSnapshot
from app.schemas import (
    CollectorStatus,
    HistoryPoint,
    HistoryResponse,
    MetricsCurrentResponse,
    RuntimeSettingsResponse,
    RuntimeSettingsUpdate,
)
from app.services.alerts import AlertService, metric_values

RANGE_DURATION = {
    "1h": timedelta(hours=1),
    "6h": timedelta(hours=6),
    "24h": timedelta(hours=24),
    "7d": timedelta(days=7),
}


class MetricsService:
    def __init__(
        self,
        settings: Settings,
        session_factory: sessionmaker[Session],
    ):
        self.settings = settings
        self.session_factory = session_factory
        self.collector = LinuxMetricsCollector(
            primary_interface=settings.primary_interface,
            max_rate=settings.max_rate_bytes_per_second,
        )
        self.alerts = AlertService(session_factory)
        self.retention_days = settings.retention_days
        self._load_runtime_settings()

        initial_status = "starting" if settings.collector_enabled else "disabled"
        self._status = CollectorStatus(status=initial_status)
        self._current: MetricsCurrentResponse | None = None
        self._task: asyncio.Task[None] | None = None
        self._condition = asyncio.Condition()
        self._last_persist = time.monotonic()
        self._last_cleanup = time.monotonic()

    def _load_runtime_settings(self) -> None:
        with self.session_factory() as session:
            rows = {
                item.key: item.value
                for item in session.scalars(
                    select(AppSetting).where(
                        AppSetting.key.in_(("retention_days", "primary_interface"))
                    )
                )
            }
        interface = rows.get("primary_interface")
        if interface:
            self.collector.set_primary_interface(interface)
        try:
            retention = int(rows.get("retention_days", self.settings.retention_days))
            if 1 <= retention <= 365:
                self.retention_days = retention
        except ValueError:
            pass

    @property
    def running(self) -> bool:
        return self._task is not None and not self._task.done()

    async def start(self) -> None:
        if self._task is not None:
            return
        await self._sample_once()
        if self.settings.collector_enabled:
            self._task = asyncio.create_task(self._run(), name="host-metrics-collector")

    async def stop(self) -> None:
        task = self._task
        self._task = None
        if task is not None:
            task.cancel()
            with contextlib.suppress(asyncio.CancelledError):
                await task
        self._status = self._status.model_copy(update={"status": "stopped"})
        async with self._condition:
            self._condition.notify_all()

    async def _run(self) -> None:
        interval = self.settings.sample_interval_seconds
        next_tick = time.monotonic() + interval
        while True:
            await asyncio.sleep(max(0.0, next_tick - time.monotonic()))
            await self._sample_once()
            next_tick += interval
            if next_tick < time.monotonic() - interval:
                next_tick = time.monotonic() + interval

    async def _sample_once(self) -> None:
        sequence = self._status.sequence + 1
        try:
            raw = await asyncio.to_thread(self.collector.collect)
            now = raw["collected_at"]
            status_name = (
                "degraded"
                if raw["collection_errors"]
                else ("running" if self.settings.collector_enabled else "disabled")
            )
            last_error = (
                "; ".join(
                    f"{section}: {error}"
                    for section, error in raw["collection_errors"].items()
                )[:1000]
                or None
            )
            self._status = CollectorStatus(
                status=status_name,
                sequence=sequence,
                last_success_at=now,
                last_error=last_error,
            )
            self._current = MetricsCurrentResponse(
                **raw,
                collector=self._status,
            )
            await asyncio.to_thread(self.alerts.evaluate, raw)
            monotonic_now = time.monotonic()
            if (
                monotonic_now - self._last_persist
                >= self.settings.persist_interval_seconds
            ):
                await asyncio.to_thread(self._persist, raw)
                self._last_persist = monotonic_now
            if (
                monotonic_now - self._last_cleanup
                >= self.settings.cleanup_interval_seconds
            ):
                await asyncio.to_thread(self.cleanup_expired)
                self._last_cleanup = monotonic_now
        # Any collector or persistence failure must degrade the stream, not kill it.
        except Exception as exc:  # noqa: BLE001
            self._status = CollectorStatus(
                status="degraded",
                sequence=sequence,
                last_success_at=self._status.last_success_at,
                last_error=f"{type(exc).__name__}: {exc}"[:1000],
            )
        finally:
            async with self._condition:
                self._condition.notify_all()

    def current(self) -> MetricsCurrentResponse:
        if self._current is None:
            return MetricsCurrentResponse(
                collected_at=None,
                collector=self._status,
                system=None,
                cpu=None,
                memory=None,
                disks=None,
                network=None,
                processes=None,
                collection_errors={"collector": "No sample has completed"},
            )
        return self._current.model_copy(update={"collector": self._status})

    async def wait_for_update(
        self, after_sequence: int, timeout: float = 30.0
    ) -> MetricsCurrentResponse:
        async with self._condition:
            if (
                self._status.sequence <= after_sequence
                and self._status.status != "stopped"
            ):
                with contextlib.suppress(asyncio.TimeoutError):
                    await asyncio.wait_for(
                        self._condition.wait_for(
                            lambda: (
                                self._status.sequence > after_sequence
                                or self._status.status == "stopped"
                            )
                        ),
                        timeout=timeout,
                    )
        return self.current()

    def _persist(self, raw: dict[str, object]) -> None:
        values = metric_values(raw)
        cpu = raw.get("cpu") or {}
        memory = raw.get("memory") or {}
        disks = raw.get("disks") or {}
        network = raw.get("network") or {}
        load = cpu.get("load") or {}  # type: ignore[union-attr]
        disk_io = disks.get("io") or {}  # type: ignore[union-attr]
        primary = network.get("primary") or {}  # type: ignore[union-attr]
        snapshot = MetricSnapshot(
            collected_at=raw["collected_at"],  # type: ignore[arg-type]
            cpu_percent=values["cpu_percent"],
            memory_percent=values["memory_percent"],
            swap_percent=_finite(memory.get("swap_percent")),  # type: ignore[union-attr]
            disk_percent=values["disk_percent"],
            load_1=_finite(load.get("one")),
            load_5=_finite(load.get("five")),
            load_15=_finite(load.get("fifteen")),
            network_upload_rate=_finite(primary.get("upload_rate_bytes_per_second")),
            network_download_rate=_finite(
                primary.get("download_rate_bytes_per_second")
            ),
            disk_read_rate=_finite(disk_io.get("read_rate_bytes_per_second")),
            disk_write_rate=_finite(disk_io.get("write_rate_bytes_per_second")),
        )
        with self.session_factory.begin() as session:
            session.add(snapshot)

    def history(self, range_name: Literal["1h", "6h", "24h", "7d"]) -> HistoryResponse:
        to_time = datetime.now(timezone.utc)
        from_time = to_time - RANGE_DURATION[range_name]
        with self.session_factory() as session:
            rows = list(
                session.scalars(
                    select(MetricSnapshot)
                    .where(MetricSnapshot.collected_at >= from_time)
                    .order_by(MetricSnapshot.collected_at.asc())
                )
            )

        max_points = 10_000
        stride = max(1, math.ceil(len(rows) / max_points))
        sampled = rows[::stride]
        if rows and sampled[-1].id != rows[-1].id:
            sampled.append(rows[-1])
        points = [HistoryPoint.model_validate(item) for item in sampled]
        return HistoryResponse(
            range=range_name,
            from_time=from_time,
            to_time=to_time,
            persisted_interval_seconds=self.settings.persist_interval_seconds * stride,
            points=points,
        )

    def cleanup_expired(self, now: datetime | None = None) -> int:
        now = now or datetime.now(timezone.utc)
        cutoff = now - timedelta(days=self.retention_days)
        stale_session_cutoff = now - timedelta(days=1)
        with self.session_factory.begin() as session:
            history_result = session.execute(
                delete(MetricSnapshot).where(MetricSnapshot.collected_at < cutoff)
            )
            session.execute(delete(AlertEvent).where(AlertEvent.occurred_at < cutoff))
            session.execute(
                delete(AuthSession).where(
                    (AuthSession.expires_at < stale_session_cutoff)
                    | (
                        (AuthSession.revoked_at.is_not(None))
                        & (AuthSession.revoked_at < stale_session_cutoff)
                    )
                )
            )
            return int(history_result.rowcount or 0)

    def runtime_settings(self) -> RuntimeSettingsResponse:
        return RuntimeSettingsResponse(
            environment=self.settings.environment,
            primary_interface=self.collector.primary_interface,
            sample_interval_seconds=self.settings.sample_interval_seconds,
            persist_interval_seconds=self.settings.persist_interval_seconds,
            retention_days=self.retention_days,
            database_url_redacted="sqlite:///<configured-path>",
            collector_enabled=self.settings.collector_enabled,
        )

    def update_runtime_settings(
        self, update: RuntimeSettingsUpdate
    ) -> RuntimeSettingsResponse:
        with self.session_factory.begin() as session:
            values = {
                "primary_interface": update.primary_interface,
                "retention_days": str(update.retention_days),
            }
            for key, value in values.items():
                setting = session.get(AppSetting, key)
                if setting is None:
                    session.add(AppSetting(key=key, value=value))
                else:
                    setting.value = value
        self.collector.set_primary_interface(update.primary_interface)
        self.retention_days = update.retention_days
        return self.runtime_settings()


def _finite(value: object) -> float | None:
    if value is None:
        return None
    try:
        number = float(value)
    except (TypeError, ValueError):
        return None
    return number if math.isfinite(number) else None
