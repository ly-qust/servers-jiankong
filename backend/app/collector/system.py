from __future__ import annotations

import ipaddress
import math
import platform
import socket
import time
from collections.abc import Callable
from datetime import datetime, timezone
from typing import Any

import psutil

from app.collector.disks import filter_real_partitions
from app.collector.processes import collect_process_summary
from app.collector.rate import CounterRateTracker


def _finite(value: float | None) -> float | None:
    if value is None:
        return None
    number = float(value)
    return number if math.isfinite(number) else None


def _address_with_prefix(address: str, netmask: str | None) -> str:
    if not netmask:
        return address
    try:
        prefix = ipaddress.ip_network(f"0.0.0.0/{netmask}").prefixlen
    except ValueError:
        try:
            prefix = ipaddress.ip_network(f"::/{netmask}").prefixlen
        except ValueError:
            return address
    return f"{address}/{prefix}"


class LinuxMetricsCollector:
    def __init__(self, primary_interface: str, max_rate: float):
        self.primary_interface = primary_interface
        self._disk_rates = CounterRateTracker(max_rate=max_rate)
        self._network_rates = CounterRateTracker(max_rate=max_rate)
        # psutil documents the first non-blocking CPU result as meaningless.
        psutil.cpu_percent(interval=None, percpu=False)
        psutil.cpu_percent(interval=None, percpu=True)

    def set_primary_interface(self, name: str) -> None:
        self.primary_interface = name

    def collect(self) -> dict[str, Any]:
        collected_at = datetime.now(timezone.utc)
        monotonic_at = time.monotonic()
        boot_time = float(psutil.boot_time())
        errors: dict[str, str] = {}

        def section(name: str, function: Callable[[], Any]) -> Any:
            try:
                return function()
            except (OSError, RuntimeError, ValueError, psutil.Error) as exc:
                errors[name] = f"{type(exc).__name__}: {exc}"
                return None

        return {
            "collected_at": collected_at,
            "system": section(
                "system", lambda: self._system_summary(collected_at, boot_time)
            ),
            "cpu": section("cpu", self._cpu_metrics),
            "memory": section("memory", self._memory_metrics),
            "disks": section(
                "disks", lambda: self._disk_metrics(monotonic_at, boot_time)
            ),
            "network": section(
                "network", lambda: self._network_metrics(monotonic_at, boot_time)
            ),
            "processes": section("processes", collect_process_summary),
            "collection_errors": errors,
        }

    @staticmethod
    def _system_summary(collected_at: datetime, boot_time: float) -> dict[str, Any]:
        system_name = platform.system()
        os_version = platform.version()
        operating_system = system_name
        if hasattr(platform, "freedesktop_os_release"):
            try:
                release = platform.freedesktop_os_release()
                operating_system = release.get("PRETTY_NAME", system_name)
                os_version = release.get("VERSION_ID", os_version)
            except OSError:
                pass
        boot = datetime.fromtimestamp(boot_time, timezone.utc)
        return {
            "hostname": socket.gethostname(),
            "operating_system": operating_system,
            "os_version": os_version,
            "kernel": platform.release(),
            "architecture": platform.machine(),
            "boot_time": boot,
            "uptime_seconds": max(0.0, collected_at.timestamp() - boot_time),
            "current_time": collected_at,
            "timezone": "Asia/Shanghai",
            "online": True,
        }

    def _cpu_metrics(self) -> dict[str, Any]:
        frequency = psutil.cpu_freq()
        load: tuple[float | None, float | None, float | None]
        try:
            values = psutil.getloadavg()
            load = tuple(_finite(value) for value in values)  # type: ignore[assignment]
        except (AttributeError, OSError):
            load = (None, None, None)

        return {
            "usage_percent": float(psutil.cpu_percent(interval=None, percpu=False)),
            "per_core_percent": [
                float(value) for value in psutil.cpu_percent(interval=None, percpu=True)
            ],
            "logical_cores": int(psutil.cpu_count(logical=True) or 0),
            "physical_cores": psutil.cpu_count(logical=False),
            "load": {"one": load[0], "five": load[1], "fifteen": load[2]},
            "frequency": {
                "supported": frequency is not None,
                "current_mhz": _finite(frequency.current) if frequency else None,
                "min_mhz": _finite(frequency.min) if frequency else None,
                "max_mhz": _finite(frequency.max) if frequency else None,
            },
            "temperature": self._temperature_metrics(),
        }

    @staticmethod
    def _temperature_metrics() -> dict[str, Any]:
        read_temperatures = getattr(psutil, "sensors_temperatures", None)
        if read_temperatures is None:
            return {
                "supported": False,
                "current_celsius": None,
                "high_celsius": None,
                "sensors": [],
            }
        try:
            groups = read_temperatures(fahrenheit=False)
        except (OSError, RuntimeError, psutil.Error):
            groups = {}

        sensors: list[dict[str, Any]] = []
        for group, entries in groups.items():
            for index, entry in enumerate(entries):
                current = _finite(entry.current)
                if current is None:
                    continue
                sensors.append(
                    {
                        "group": group,
                        "label": entry.label or f"sensor-{index + 1}",
                        "current_celsius": current,
                        "high_celsius": _finite(entry.high),
                        "critical_celsius": _finite(entry.critical),
                    }
                )
        if not sensors:
            return {
                "supported": False,
                "current_celsius": None,
                "high_celsius": None,
                "sensors": [],
            }
        current_values = [item["current_celsius"] for item in sensors]
        high_values = [
            item["high_celsius"] for item in sensors if item["high_celsius"] is not None
        ]
        return {
            "supported": True,
            "current_celsius": max(current_values),
            "high_celsius": max(high_values) if high_values else None,
            "sensors": sensors,
        }

    @staticmethod
    def _memory_metrics() -> dict[str, Any]:
        memory = psutil.virtual_memory()
        swap = psutil.swap_memory()
        return {
            "total_bytes": int(memory.total),
            "used_bytes": int(memory.used),
            "available_bytes": int(memory.available),
            "cached_bytes": int(getattr(memory, "cached", 0)),
            "free_bytes": int(memory.free),
            "usage_percent": float(memory.percent),
            "swap_total_bytes": int(swap.total),
            "swap_used_bytes": int(swap.used),
            "swap_free_bytes": int(swap.free),
            "swap_percent": float(swap.percent),
        }

    def _disk_metrics(self, monotonic_at: float, boot_time: float) -> dict[str, Any]:
        filesystems: list[dict[str, Any]] = []
        partitions = filter_real_partitions(list(psutil.disk_partitions(all=False)))
        for partition in partitions:
            try:
                usage = psutil.disk_usage(partition.mountpoint)
            except (OSError, PermissionError):
                continue
            if usage.total <= 0:
                continue
            filesystems.append(
                {
                    "device": partition.device,
                    "mountpoint": partition.mountpoint,
                    "filesystem": partition.fstype,
                    "options": partition.opts,
                    "total_bytes": int(usage.total),
                    "used_bytes": int(usage.used),
                    "free_bytes": int(usage.free),
                    "usage_percent": float(usage.percent),
                }
            )

        counters = psutil.disk_io_counters(perdisk=False, nowrap=True)
        io: dict[str, Any] | None = None
        if counters is not None:
            byte_counters = {
                "read": int(counters.read_bytes),
                "write": int(counters.write_bytes),
            }
            rates = self._disk_rates.sample(
                "aggregate", byte_counters, monotonic_at, boot_time
            )
            io = {
                "read_bytes": byte_counters["read"],
                "write_bytes": byte_counters["write"],
                "read_count": int(counters.read_count),
                "write_count": int(counters.write_count),
                "read_rate_bytes_per_second": rates["read"],
                "write_rate_bytes_per_second": rates["write"],
            }
        return {"filesystems": filesystems, "io": io}

    def _network_metrics(self, monotonic_at: float, boot_time: float) -> dict[str, Any]:
        addresses = psutil.net_if_addrs()
        stats = psutil.net_if_stats()
        counters = psutil.net_io_counters(pernic=True, nowrap=True)
        names = sorted(set(addresses) | set(stats) | set(counters))
        interfaces: list[dict[str, Any]] = []

        for name in names:
            ipv4: list[str] = []
            ipv6: list[str] = []
            mac: str | None = None
            for address in addresses.get(name, []):
                if address.family == socket.AF_INET:
                    ipv4.append(_address_with_prefix(address.address, address.netmask))
                elif address.family == socket.AF_INET6:
                    ipv6.append(_address_with_prefix(address.address, address.netmask))
                elif address.family == getattr(psutil, "AF_LINK", object()):
                    mac = address.address or None

            stat = stats.get(name)
            io = counters.get(name)
            rates: dict[str, float | None] = {"sent": None, "received": None}
            if io is not None:
                rates = self._network_rates.sample(
                    name,
                    {"sent": int(io.bytes_sent), "received": int(io.bytes_recv)},
                    monotonic_at,
                    boot_time,
                )
            interfaces.append(
                {
                    "name": name,
                    "is_up": bool(stat.isup) if stat else False,
                    "mtu": int(stat.mtu) if stat else None,
                    "speed_mbps": int(stat.speed) if stat and stat.speed > 0 else None,
                    "mac": mac,
                    "ipv4": ipv4,
                    "ipv6": ipv6,
                    "bytes_sent": int(io.bytes_sent) if io else None,
                    "bytes_received": int(io.bytes_recv) if io else None,
                    "upload_rate_bytes_per_second": rates["sent"],
                    "download_rate_bytes_per_second": rates["received"],
                }
            )

        primary = next(
            (item for item in interfaces if item["name"] == self.primary_interface),
            None,
        )
        return {
            "primary_interface": self.primary_interface,
            "primary": primary,
            "interfaces": interfaces,
        }
