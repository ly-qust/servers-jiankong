from __future__ import annotations

import math
import sys
from collections import Counter
from datetime import datetime, timezone
from typing import Any, Literal

import psutil

PROCESS_SORT_FIELDS = {
    "pid",
    "name",
    "username",
    "status",
    "cpu_percent",
    "memory_percent",
    "memory_rss_bytes",
    "create_time",
}


def collect_process_summary() -> dict[str, Any]:
    # The service targets Linux; querying every Windows process status can take
    # longer than the two-second sampling interval. Keep the real count there
    # and expose an empty distribution as an explicit degradation.
    if not sys.platform.startswith("linux"):
        return {"total": len(psutil.pids()), "status_counts": {}}

    status_counts: Counter[str] = Counter()
    total = 0
    for process in psutil.process_iter(attrs=["status"], ad_value=None):
        total += 1
        status_counts[str(process.info.get("status") or "unknown")] += 1
    return {"total": total, "status_counts": dict(status_counts)}


def _number(value: Any) -> float | None:
    if value is None:
        return None
    try:
        number = float(value)
    except (TypeError, ValueError):
        return None
    return number if math.isfinite(number) else None


def collect_processes(
    search: str,
    sort_by: str,
    sort_order: Literal["asc", "desc"],
    page: int,
    page_size: int,
) -> dict[str, Any]:
    if sort_by not in PROCESS_SORT_FIELDS:
        raise ValueError("unsupported process sort field")

    all_items: list[dict[str, Any]] = []
    status_counts: Counter[str] = Counter()
    attributes = [
        "pid",
        "name",
        "username",
        "status",
        "cpu_percent",
        "memory_percent",
        "memory_info",
        "create_time",
    ]
    for process in psutil.process_iter(attrs=attributes, ad_value=None):
        info = process.info
        status = str(info.get("status") or "unknown")
        status_counts[status] += 1
        memory_info = info.get("memory_info")
        created = _number(info.get("create_time"))
        all_items.append(
            {
                "pid": int(info["pid"]),
                "name": str(info.get("name") or "[unknown]"),
                "username": info.get("username"),
                "status": status,
                "cpu_percent": _number(info.get("cpu_percent")),
                "memory_percent": _number(info.get("memory_percent")),
                "memory_rss_bytes": (
                    int(memory_info.rss) if memory_info is not None else None
                ),
                "create_time": (
                    datetime.fromtimestamp(created, timezone.utc)
                    if created is not None
                    else None
                ),
            }
        )

    query = search.strip().casefold()
    if query:
        filtered = [
            item
            for item in all_items
            if query in item["name"].casefold()
            or query in str(item["pid"])
            or query in str(item["username"] or "").casefold()
        ]
    else:
        filtered = all_items

    def sort_key(item: dict[str, Any]) -> Any:
        value = item[sort_by]
        if isinstance(value, str):
            value = value.casefold()
        return value

    populated = [item for item in filtered if item[sort_by] is not None]
    missing = [item for item in filtered if item[sort_by] is None]
    populated.sort(key=sort_key, reverse=sort_order == "desc")
    filtered = populated + missing
    total = len(filtered)
    pages = max(1, math.ceil(total / page_size))
    offset = (page - 1) * page_size
    return {
        "summary": {"total": len(all_items), "status_counts": dict(status_counts)},
        "page": page,
        "page_size": page_size,
        "total": total,
        "pages": pages,
        "sort_by": sort_by,
        "sort_order": sort_order,
        "items": filtered[offset : offset + page_size],
    }
