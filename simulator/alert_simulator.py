import random
from uuid import NAMESPACE_URL, uuid5

from app.schemas.alert import Alert


def generate_alerts(seed: int) -> list[Alert]:
    rng = random.Random(seed)

    # Alert generation will go here.

    alerts = []

    cpu_value = rng.randint(90, 99)

    cpu_payload = {
        "alert_id": str(uuid5(NAMESPACE_URL, f"incident-triage:{seed}:cpu")),
        "schema_version": "1.0",
        "alert_source": "Azure Monitor",
        "alert_type": "cpu_high",
        "service_name": "payment-api",
        "environment": "production",
        "severity": "critical",
        "description": f"CPU utilization reached {cpu_value}%.",
        "observed_at": "2026-12-23T18:30:00Z",
        "metric": {
            "name": "cpu_utilization",
            "observed_value": cpu_value,
            "threshold": 85,
            "unit": "percent",
        },
    }

    alerts.append(Alert.model_validate(cpu_payload))

    deployment_payload = {
        "alert_id": str(uuid5(NAMESPACE_URL, f"incident-triage:{seed}:deployment")),
        "schema_version": "1.0",
        "alert_source": "Azure Monitor",
        "alert_type": "deployment_failed",
        "service_name": "payment-api",
        "environment": "staging",
        "severity": "medium",
        "description": "Deployment failed during application startup.",
        "observed_at": "2026-12-23T18:30:00Z",
    }

    alerts.append(Alert.model_validate(deployment_payload))

    database_payload = {
        "alert_id": str(uuid5(NAMESPACE_URL, f"incident-triage:{seed}:database")),
        "schema_version": "1.0",
        "alert_source": "Azure Monitor",
        "alert_type": "database_issue",
        "service_name": "payment-api",
        "environment": "production",
        "severity": "high",
        "description": "Database connection requests are timing out.",
        "observed_at": "2026-12-23T18:30:00Z",
    }

    alerts.append(Alert.model_validate(database_payload))

    noisy_payload = {
        "alert_id": str(uuid5(NAMESPACE_URL, f"incident-triage:{seed}:noisy")),
        "schema_version": "1.0",
        "alert_source": "Azure Monitor",
        "alert_type": "cpu_high",
        "service_name": "notification-api",
        "environment": "production",
        "severity": "low",
        "description": "Brief CPU spike detected without service degradation.",
        "observed_at": "2026-12-23T18:30:00Z",
        "metric": {
            "name": "cpu_utilization",
            "observed_value": 87,
            "threshold": 85,
            "unit": "percent",
        },
    }

    alerts.append(Alert.model_validate(noisy_payload))

    return alerts