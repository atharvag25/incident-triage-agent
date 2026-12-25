from datetime import datetime, timedelta
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator

from app.schemas.alert import Environment


class DiagnosticQuery(BaseModel):
    model_config = ConfigDict(extra="forbid")

    service_name: str = Field(min_length=1)
    environment: Environment


class LogQuery(DiagnosticQuery):
    since_minutes: int = Field(default=60, ge=1, le=1440)
    limit: int = Field(default=50, ge=1, le=100)


class LogEntry(BaseModel):
    model_config = ConfigDict(extra="forbid")

    timestamp: datetime
    level: Literal["debug", "info", "warning", "error", "critical"]
    service_name: str
    environment: Environment
    message: str
    correlation_id: str | None = None

    @field_validator("timestamp")
    @classmethod
    def validate_utc_timestamp(cls, value: datetime) -> datetime:
        if value.tzinfo is None or value.utcoffset() != timedelta(0):
            raise ValueError("timestamp must be a UTC timestamp")
        return value


class DeploymentQuery(DiagnosticQuery):
    limit: int = Field(default=10, ge=1, le=50)


class DeploymentRecord(BaseModel):
    model_config = ConfigDict(extra="forbid")

    deployment_id: str = Field(min_length=1)
    service_name: str
    environment: Environment
    version: str = Field(min_length=1)
    status: Literal["succeeded", "failed", "running"]
    started_at: datetime
    completed_at: datetime | None = None
    summary: str

    @field_validator("started_at", "completed_at")
    @classmethod
    def validate_utc_timestamp(
        cls, value: datetime | None
    ) -> datetime | None:
        if value is not None and (
            value.tzinfo is None or value.utcoffset() != timedelta(0)
        ):
            raise ValueError("timestamps must be UTC")
        return value


class HealthQuery(DiagnosticQuery):
    pass


class HealthCheck(BaseModel):
    model_config = ConfigDict(extra="forbid")

    name: str = Field(min_length=1)
    status: Literal["healthy", "degraded", "unhealthy"]
    details: str


class ServiceHealth(BaseModel):
    model_config = ConfigDict(extra="forbid")

    service_name: str
    environment: Environment
    status: Literal["healthy", "degraded", "unhealthy", "unknown"]
    checked_at: datetime
    checks: list[HealthCheck]

    @field_validator("checked_at")
    @classmethod
    def validate_utc_timestamp(cls, value: datetime) -> datetime:
        if value.tzinfo is None or value.utcoffset() != timedelta(0):
            raise ValueError("checked_at must be a UTC timestamp")
        return value
