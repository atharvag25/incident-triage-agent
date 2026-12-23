from datetime import timedelta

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


def get_recent_logs(query: LogQuery) -> list[LogEntry]:
    try:
        cutoff = REFERENCE_TIME - timedelta(minutes=query.since_minutes)
        matching = [
            log for log in MOCK_LOGS
            if log.service_name == query.service_name
            and log.timestamp >= cutoff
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
    query: DeploymentQuery,
) -> list[DeploymentRecord]:
    try:
        matching = [
            deployment for deployment in MOCK_DEPLOYMENTS
            if deployment.service_name == query.service_name
            and deployment.environment == query.environment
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


def check_service_health(query: HealthQuery) -> ServiceHealth:
    try:
        for health in MOCK_HEALTH:
            if (
                health.service_name == query.service_name
                and health.environment == query.environment
            ):
                return health

        return ServiceHealth(
            service_name=query.service_name,
            environment=query.environment,
            status="unknown",
            checked_at=REFERENCE_TIME,
            checks=[],
        )
    except Exception as exc:
        raise DiagnosticToolError(
            "check_service_health",
            "Unable to retrieve service health.",
        ) from exc
