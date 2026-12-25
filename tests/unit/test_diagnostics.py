import pytest

from app.schemas.alert import Environment
from app.schemas.diagnostic import (
    DeploymentQuery,
    HealthQuery,
    LogQuery,
)
from app.tools.diagnostics import (
    check_service_health,
    get_deployment_history,
    get_recent_logs,
)
from app.tools.errors import DiagnosticToolError


def test_get_recent_logs_filters_by_service():
    logs = get_recent_logs(
        LogQuery(
            service_name="payment-api",
            environment=Environment.PRODUCTION,
        )
    )

    assert len(logs) == 3
    assert all(log.service_name == "payment-api" for log in logs)


def test_get_recent_logs_respects_limit():
    logs = get_recent_logs(
        LogQuery(
            service_name="payment-api",
            environment=Environment.PRODUCTION,
            limit=1,
        )
    )

    assert len(logs) == 1
    assert logs[0].level == "error"


def test_get_deployment_history_filters_by_service_and_environment():
    deployments = get_deployment_history(
        DeploymentQuery(
            service_name="payment-api",
            environment=Environment.PRODUCTION,
        )
    )

    assert len(deployments) == 2
    assert deployments[0].status == "failed"
    assert all(
        deployment.environment == Environment.PRODUCTION
        for deployment in deployments
    )


def test_get_deployment_history_respects_limit():
    deployments = get_deployment_history(
        DeploymentQuery(
            service_name="payment-api",
            environment=Environment.PRODUCTION,
            limit=1,
        )
    )

    assert len(deployments) == 1


def test_check_service_health_returns_known_service():
    health = check_service_health(
        HealthQuery(
            service_name="payment-api",
            environment=Environment.PRODUCTION,
        )
    )

    assert health.status == "degraded"
    assert len(health.checks) == 2


def test_check_service_health_returns_unknown_for_missing_service():
    health = check_service_health(
        HealthQuery(
            service_name="unknown-api",
            environment=Environment.PRODUCTION,
        )
    )

    assert health.status == "unknown"
    assert health.checks == []


def test_get_recent_logs_wraps_source_failure(monkeypatch):
    monkeypatch.setattr("app.tools.diagnostics.MOCK_LOGS", None)

    query = LogQuery(
        service_name="payment-api",
        environment=Environment.PRODUCTION,
    )

    with pytest.raises(DiagnosticToolError) as exc_info:
        get_recent_logs(query)

    assert exc_info.value.tool_name == "get_recent_logs"
    assert exc_info.value.code == "diagnostic_source_unavailable"
    assert exc_info.value.retryable is True
    assert isinstance(exc_info.value.__cause__, TypeError)


def test_get_deployment_history_wraps_source_failure(monkeypatch):
    monkeypatch.setattr(
        "app.tools.diagnostics.MOCK_DEPLOYMENTS", None
    )

    query = DeploymentQuery(
        service_name="payment-api",
        environment=Environment.PRODUCTION,
    )

    with pytest.raises(DiagnosticToolError) as exc_info:
        get_deployment_history(query)

    assert exc_info.value.tool_name == "get_deployment_history"
    assert isinstance(exc_info.value.__cause__, TypeError)


def test_check_service_health_wraps_source_failure(monkeypatch):
    monkeypatch.setattr("app.tools.diagnostics.MOCK_HEALTH", None)

    query = HealthQuery(
        service_name="payment-api",
        environment=Environment.PRODUCTION,
    )

    with pytest.raises(DiagnosticToolError) as exc_info:
        check_service_health(query)

    assert exc_info.value.tool_name == "check_service_health"
    assert isinstance(exc_info.value.__cause__, TypeError)

def test_get_recent_logs_filters_by_environment():
    logs = get_recent_logs(
        LogQuery(
            service_name="payment-api",
            environment=Environment.STAGING,
        )
    )

    assert logs == []