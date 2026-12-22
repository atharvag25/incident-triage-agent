
from datetime import datetime, timedelta
from enum import Enum
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, field_validator


class Severity(str, Enum):
    CRITICAL = "critical"
    HIGH = "high"
    MEDIUM = "medium"
    LOW = "low"


class Environment(str, Enum):
    PRODUCTION = "production"
    STAGING = "staging"
    DEVELOPMENT = "development"


class AlertType(str, Enum):
    CPU_HIGH = "cpu_high"
    MEMORY_HIGH = "memory_high"
    DISK_USAGE_HIGH = "disk_usage_high"
    LATENCY_HIGH = "latency_high"
    ERROR_RATE_HIGH = "error_rate_high"
    SERVICE_UNAVAILABLE = "service_unavailable"
    DEPLOYMENT_FAILED = "deployment_failed"
    DATABASE_ISSUE = "database_issue"
    QUEUE_BACKLOG_HIGH = "queue_backlog_high"
    NETWORK_ISSUE = "network_issue"


class Metric(BaseModel):
    model_config = ConfigDict(extra="forbid")

    name: str = Field(min_length=1)
    observed_value: int | float = Field(allow_inf_nan=False)
    threshold: int | float = Field(allow_inf_nan=False)
    unit: str = Field(min_length=1)


class Alert(BaseModel):
    model_config = ConfigDict(extra="forbid")

    alert_id: UUID
    schema_version: Literal["1.0"]
    alert_source: str = Field(min_length=1)
    alert_type: AlertType
    service_name: str = Field(min_length=1)
    environment: Environment
    resource_id: str | None = Field(default=None, min_length=1)
    severity: Severity
    description: str = Field(min_length=1)
    observed_at: datetime
    metric: Metric | None = None
    correlation_id: str | None = Field(default=None, min_length=1)

    @field_validator("observed_at")
    @classmethod
    def validate_utc_timestamp(cls, value: datetime) -> datetime:
        if value.tzinfo is None or value.utcoffset() != timedelta(0):
            raise ValueError("observed_at must be a UTC timestamp")
        return value
