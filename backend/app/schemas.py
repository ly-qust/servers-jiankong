from __future__ import annotations

from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator


class ApiModel(BaseModel):
    model_config = ConfigDict(from_attributes=True)


class UserPublic(ApiModel):
    id: int
    username: str
    is_active: bool
    created_at: datetime


class LoginRequest(BaseModel):
    username: str = Field(min_length=1, max_length=64)
    password: str = Field(min_length=1, max_length=1024)


class LoginResponse(BaseModel):
    user: UserPublic
    expires_at: datetime
    csrf_token: str


class MessageResponse(BaseModel):
    message: str


class CollectorStatus(BaseModel):
    status: Literal["starting", "running", "degraded", "stopped", "disabled"]
    sequence: int = 0
    last_success_at: datetime | None = None
    last_error: str | None = None


class HealthResponse(BaseModel):
    status: Literal["ok", "degraded"]
    app: str
    version: str
    current_time: datetime
    collector_running: bool


class SystemSummary(BaseModel):
    hostname: str
    operating_system: str
    os_version: str
    kernel: str
    architecture: str
    boot_time: datetime
    uptime_seconds: float
    current_time: datetime
    timezone: str = "Asia/Shanghai"
    online: bool = True


class CpuLoad(BaseModel):
    one: float | None
    five: float | None
    fifteen: float | None


class CpuFrequency(BaseModel):
    supported: bool
    current_mhz: float | None = None
    min_mhz: float | None = None
    max_mhz: float | None = None


class TemperatureSensor(BaseModel):
    group: str
    label: str
    current_celsius: float
    high_celsius: float | None = None
    critical_celsius: float | None = None


class CpuTemperature(BaseModel):
    supported: bool
    current_celsius: float | None = None
    high_celsius: float | None = None
    sensors: list[TemperatureSensor] = Field(default_factory=list)


class CpuMetrics(BaseModel):
    usage_percent: float
    per_core_percent: list[float]
    logical_cores: int
    physical_cores: int | None
    load: CpuLoad
    frequency: CpuFrequency
    temperature: CpuTemperature


class MemoryMetrics(BaseModel):
    total_bytes: int
    used_bytes: int
    available_bytes: int
    cached_bytes: int
    free_bytes: int
    usage_percent: float
    swap_total_bytes: int
    swap_used_bytes: int
    swap_free_bytes: int
    swap_percent: float


class DiskFilesystem(BaseModel):
    device: str
    mountpoint: str
    filesystem: str
    options: str
    total_bytes: int
    used_bytes: int
    free_bytes: int
    usage_percent: float


class DiskIOMetrics(BaseModel):
    read_bytes: int
    write_bytes: int
    read_count: int
    write_count: int
    read_rate_bytes_per_second: float | None
    write_rate_bytes_per_second: float | None


class DiskMetrics(BaseModel):
    filesystems: list[DiskFilesystem]
    io: DiskIOMetrics | None


class NetworkInterface(BaseModel):
    name: str
    is_up: bool
    mtu: int | None
    speed_mbps: int | None
    mac: str | None
    ipv4: list[str] = Field(default_factory=list)
    ipv6: list[str] = Field(default_factory=list)
    bytes_sent: int | None
    bytes_received: int | None
    upload_rate_bytes_per_second: float | None
    download_rate_bytes_per_second: float | None


class NetworkMetrics(BaseModel):
    primary_interface: str
    primary: NetworkInterface | None
    interfaces: list[NetworkInterface]


class ProcessSummary(BaseModel):
    total: int
    status_counts: dict[str, int]


class MetricsCurrentResponse(BaseModel):
    collected_at: datetime | None
    collector: CollectorStatus
    system: SystemSummary | None
    cpu: CpuMetrics | None
    memory: MemoryMetrics | None
    disks: DiskMetrics | None
    network: NetworkMetrics | None
    processes: ProcessSummary | None
    collection_errors: dict[str, str] = Field(default_factory=dict)


class HistoryPoint(ApiModel):
    collected_at: datetime
    cpu_percent: float | None
    memory_percent: float | None
    swap_percent: float | None
    disk_percent: float | None
    load_1: float | None
    load_5: float | None
    load_15: float | None
    network_upload_rate: float | None
    network_download_rate: float | None
    disk_read_rate: float | None
    disk_write_rate: float | None


class HistoryResponse(BaseModel):
    range: Literal["1h", "6h", "24h", "7d"]
    from_time: datetime
    to_time: datetime
    persisted_interval_seconds: float
    points: list[HistoryPoint]


class ProcessItem(BaseModel):
    pid: int
    name: str
    username: str | None
    status: str
    cpu_percent: float | None
    memory_percent: float | None
    memory_rss_bytes: int | None
    create_time: datetime | None


class ProcessListResponse(BaseModel):
    summary: ProcessSummary
    page: int
    page_size: int
    total: int
    pages: int
    sort_by: str
    sort_order: Literal["asc", "desc"]
    items: list[ProcessItem]


class AlertRulePublic(ApiModel):
    id: int
    metric: str
    name: str
    enabled: bool
    threshold: float
    comparison: str
    consecutive_samples: int
    severity: str
    created_at: datetime
    updated_at: datetime


class AlertRulesResponse(BaseModel):
    rules: list[AlertRulePublic]


class AlertRuleUpdate(BaseModel):
    id: int
    enabled: bool
    threshold: float = Field(ge=0, le=1_000_000)
    severity: Literal["warning", "critical"] = "warning"


class AlertRulesUpdateRequest(BaseModel):
    rules: list[AlertRuleUpdate] = Field(min_length=1, max_length=16)

    @field_validator("rules")
    @classmethod
    def unique_ids(cls, rules: list[AlertRuleUpdate]) -> list[AlertRuleUpdate]:
        if len({item.id for item in rules}) != len(rules):
            raise ValueError("rule ids must be unique")
        return rules


class AlertEventPublic(ApiModel):
    id: int
    rule_id: int
    metric: str
    rule_name: str
    event_type: Literal["triggered", "recovered"]
    severity: str
    value: float
    threshold: float
    message: str
    occurred_at: datetime


class AlertEventsResponse(BaseModel):
    page: int
    page_size: int
    total: int
    pages: int
    items: list[AlertEventPublic]


class RuntimeSettingsResponse(BaseModel):
    environment: str
    timezone: str = "Asia/Shanghai"
    primary_interface: str
    sample_interval_seconds: float
    persist_interval_seconds: float
    retention_days: int
    database_url_redacted: str
    collector_enabled: bool


class RuntimeSettingsUpdate(BaseModel):
    primary_interface: str = Field(min_length=1, max_length=64)
    retention_days: int = Field(ge=1, le=365)

    @field_validator("primary_interface")
    @classmethod
    def validate_interface(cls, value: str) -> str:
        value = value.strip()
        if not value or any(char.isspace() or char in "/\\" for char in value):
            raise ValueError("invalid interface name")
        return value
