from datetime import datetime, timedelta

from app.schemas.diagnostic import (
    DeploymentQuery,
    DeploymentRecord,
    HealthQuery,
    LogEntry,
    LogQuery,
    ServiceHealth,
)
from app.tools.errors import DiagnosticToolError
from app.tools.mock_data import (
    MOCK_DEPLOYMENTS,
    MOCK_HEALTH,
    MOCK_LOGS,
    REFERENCE_TIME,
)

HEALTH_MAX_AGE = timedelta(minutes=15)


def get_recent_logs(
    query: LogQuery, *, as_of: datetime = REFERENCE_TIME
) -> list[LogEntry]:
    try:
        cutoff = as_of - timedelta(minutes=query.since_minutes)
        matching = [
            log for log in MOCK_LOGS
            if log.service_name == query.service_name
            and log.environment == query.environment
            and cutoff <= log.timestamp <= as_of
        ]
        return sorted(
            matching, key=lambda log: log.timestamp, reverse=True
        )[:query.limit]
    except Exception as exc:
        raise DiagnosticToolError(
            "get_recent_logs",
            "Unable to retrieve recent logs.",
        ) from exc


def get_deployment_history(
    query: DeploymentQuery, *, as_of: datetime = REFERENCE_TIME
) -> list[DeploymentRecord]:
    """Only completed records have a summary we can safely show as of the alert."""
    try:
        matching = [
            deployment for deployment in MOCK_DEPLOYMENTS
            if deployment.service_name == query.service_name
            and deployment.environment == query.environment
            and deployment.status != "running"
            and deployment.completed_at is not None
            and deployment.started_at <= deployment.completed_at <= as_of
        ]
        return sorted(
            matching,
            key=lambda deployment: deployment.started_at,
            reverse=True,
        )[:query.limit]
    except Exception as exc:
        raise DiagnosticToolError(
            "get_deployment_history",
            "Unable to retrieve deployment history.",
        ) from exc


def check_service_health(
    query: HealthQuery, *, as_of: datetime = REFERENCE_TIME
) -> ServiceHealth:
    """Use the latest snapshot at most 15 minutes old, inclusive."""
    try:
        candidates = [
            health for health in MOCK_HEALTH
            if health.service_name == query.service_name
            and health.environment == query.environment
            and timedelta(0) <= as_of - health.checked_at <= HEALTH_MAX_AGE
        ]
        if candidates:
            return max(candidates, key=lambda health: health.checked_at)

        return ServiceHealth(
            service_name=query.service_name,
            environment=query.environment,
            status="unknown",
            checked_at=as_of,
            checks=[],
        )
    except Exception as exc:
        raise DiagnosticToolError(
            "check_service_health",
            "Unable to retrieve service health.",
        ) from exc
