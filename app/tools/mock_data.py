from datetime import datetime, timezone

from app.schemas.alert import Environment
from app.schemas.diagnostic import (
    DeploymentRecord,
    HealthCheck,
    LogEntry,
    ServiceHealth,
)

REFERENCE_TIME = datetime(2026, 12, 23, 18, 30, tzinfo=timezone.utc)

MOCK_LOGS = [
    LogEntry(
        timestamp=datetime(2026, 12, 23, 18, 29, tzinfo=timezone.utc),
        level="error",
        service_name="payment-api",
        environment=Environment.PRODUCTION,
        message="Database connection timed out",
        correlation_id="corr-payment-001",
    ),
    LogEntry(
        timestamp=datetime(2026, 12, 23, 18, 28, tzinfo=timezone.utc),
        level="warning",
        service_name="payment-api",
        environment=Environment.PRODUCTION,
        message="Database connection pool usage reached 90%",
        correlation_id="corr-payment-001",
    ),
    LogEntry(
        timestamp=datetime(2026, 12, 23, 18, 25, tzinfo=timezone.utc),
        level="info",
        service_name="payment-api",
        environment=Environment.PRODUCTION,
        message="Payment API request processing started",
        correlation_id="corr-payment-002",
    ),
    LogEntry(
        timestamp=datetime(2026, 12, 23, 18, 29, tzinfo=timezone.utc),
        level="warning",
        service_name="notification-api",
        environment=Environment.PRODUCTION,
        message="CPU usage exceeded warning threshold",
        correlation_id="corr-notification-001",
    ),
]

MOCK_DEPLOYMENTS = [
    DeploymentRecord(
        deployment_id="deploy-payment-002",
        service_name="payment-api",
        environment=Environment.PRODUCTION,
        version="2.1.0",
        status="failed",
        started_at=datetime(2026, 12, 23, 17, 50, tzinfo=timezone.utc),
        completed_at=datetime(2026, 12, 23, 17, 55, tzinfo=timezone.utc),
        summary="Deployment failed during database migration.",
    ),
    DeploymentRecord(
        deployment_id="deploy-payment-001",
        service_name="payment-api",
        environment=Environment.PRODUCTION,
        version="2.0.9",
        status="succeeded",
        started_at=datetime(2026, 12, 22, 16, 0, tzinfo=timezone.utc),
        completed_at=datetime(2026, 12, 22, 16, 4, tzinfo=timezone.utc),
        summary="Previous deployment completed successfully.",
    ),
    DeploymentRecord(
        deployment_id="deploy-notification-001",
        service_name="notification-api",
        environment=Environment.PRODUCTION,
        version="1.4.2",
        status="succeeded",
        started_at=datetime(2026, 12, 23, 15, 0, tzinfo=timezone.utc),
        completed_at=datetime(2026, 12, 23, 15, 3, tzinfo=timezone.utc),
        summary="Notification service deployment succeeded.",
    ),
]

MOCK_HEALTH = [
    ServiceHealth(
        service_name="payment-api",
        environment=Environment.PRODUCTION,
        status="degraded",
        checked_at=REFERENCE_TIME,
        checks=[
            HealthCheck(
                name="api",
                status="healthy",
                details="API endpoint is responding.",
            ),
            HealthCheck(
                name="database",
                status="unhealthy",
                details="Database connection timeout detected.",
            ),
        ],
    ),
    ServiceHealth(
        service_name="notification-api",
        environment=Environment.PRODUCTION,
        status="healthy",
        checked_at=REFERENCE_TIME,
        checks=[
            HealthCheck(
                name="api",
                status="healthy",
                details="API endpoint is responding.",
            ),
            HealthCheck(
                name="queue",
                status="healthy",
                details="Queue processing is operational.",
            ),
        ],
    ),
]
