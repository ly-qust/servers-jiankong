from __future__ import annotations

from functools import lru_cache

from pydantic import Field, field_validator, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_prefix="MONITOR_",
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore",
    )

    environment: str = "development"
    app_name: str = "Linux Server Monitor"
    host: str = "0.0.0.0"
    port: int = Field(default=8000, ge=1, le=65535)
    database_url: str = "sqlite:///./data/monitor.db"
    cors_origins: str = (
        "http://localhost:5173,http://127.0.0.1:5173,http://192.168.100.130:5173"
    )

    collector_enabled: bool = True
    sample_interval_seconds: float = Field(default=2.0, ge=0.5, le=60.0)
    persist_interval_seconds: float = Field(default=10.0, ge=1.0, le=3600.0)
    retention_days: int = Field(default=7, ge=1, le=365)
    cleanup_interval_seconds: float = Field(default=3600.0, ge=60.0, le=86400.0)
    primary_interface: str = Field(default="ens33", min_length=1, max_length=64)
    max_rate_bytes_per_second: float = Field(default=100 * 1024**3, gt=0)

    session_ttl_seconds: int = Field(default=8 * 3600, ge=300, le=30 * 86400)
    session_cookie_name: str = "monitor_session"
    csrf_cookie_name: str = "monitor_csrf"
    cookie_secure: bool = False
    request_timeout_seconds: float = Field(default=30.0, ge=1.0, le=300.0)
    login_rate_limit: int = Field(default=5, ge=1, le=100)
    login_rate_window_seconds: int = Field(default=60, ge=10, le=3600)

    @field_validator("primary_interface")
    @classmethod
    def validate_interface(cls, value: str) -> str:
        value = value.strip()
        if not value or any(char.isspace() or char in "/\\" for char in value):
            raise ValueError("primary_interface is not a valid interface name")
        return value

    @model_validator(mode="after")
    def validate_intervals(self) -> Settings:
        if self.persist_interval_seconds < self.sample_interval_seconds:
            raise ValueError(
                "persist_interval_seconds must be at least sample_interval_seconds"
            )
        return self

    @property
    def cors_origin_list(self) -> list[str]:
        return [
            origin.strip() for origin in self.cors_origins.split(",") if origin.strip()
        ]

    @property
    def is_production(self) -> bool:
        return self.environment.lower() == "production"


@lru_cache
def get_settings() -> Settings:
    return Settings()
