import json
from datetime import datetime, timezone
from pathlib import Path
from uuid import NAMESPACE_URL, uuid5

from app.schemas.alert import Alert

OUTPUT = Path("data/evaluation/incidents.json")
OBSERVED_AT = datetime(2026, 12, 23, 18, 30, tzinfo=timezone.utc)

CASES = [
    {
        "id": "cpu-production-critical",
        "type": "cpu_high",
        "service": "payment-api",
        "environment": "production",
        "severity": "critical",
        "description": "CPU utilization reached 96%.",
        "cause": "resource_saturation",
        "noisy": False,
        "metric": ("cpu_utilization", 96, 85, "percent"),
    },
    {
        "id": "cpu-noisy-low",
        "type": "cpu_high",
        "service": "notification-api",
        "environment": "production",
        "severity": "low",
        "description": "Brief CPU spike detected without service degradation.",
        "cause": "transient_cpu_spike",
        "noisy": True,
        "metric": ("cpu_utilization", 87, 85, "percent"),
    },
    {
        "id": "memory-high",
        "type": "memory_high",
        "service": "payment-api",
        "environment": "production",
        "severity": "high",
        "description": "Memory utilization reached 92%.",
        "cause": "memory_pressure",
        "noisy": False,
        "metric": ("memory_utilization", 92, 85, "percent"),
    },
    {
        "id": "disk-high",
        "type": "disk_usage_high",
        "service": "reporting-api",
        "environment": "production",
        "severity": "high",
        "description": "Disk utilization reached 94%.",
        "cause": "disk_capacity_pressure",
        "noisy": False,
        "metric": ("disk_utilization", 94, 85, "percent"),
    },
    {
        "id": "latency-high",
        "type": "latency_high",
        "service": "checkout-api",
        "environment": "production",
        "severity": "high",
        "description": "Request latency exceeded the configured threshold.",
        "cause": "request_latency",
        "noisy": False,
        "metric": ("request_latency", 1800, 1000, "ms"),
    },
    {
        "id": "error-rate-high",
        "type": "error_rate_high",
        "service": "checkout-api",
        "environment": "production",
        "severity": "critical",
        "description": "Application error rate increased above threshold.",
        "cause": "elevated_error_rate",
        "noisy": False,
        "metric": ("error_rate", 12, 5, "percent"),
    },
    {
        "id": "service-unavailable",
        "type": "service_unavailable",
        "service": "catalog-api",
        "environment": "production",
        "severity": "critical",
        "description": "Service health endpoint is unavailable.",
        "cause": "service_unavailable",
        "noisy": False,
    },
    {
        "id": "deployment-failed",
        "type": "deployment_failed",
        "service": "payment-api",
        "environment": "staging",
        "severity": "medium",
        "description": "Deployment failed during application startup.",
        "cause": "deployment_startup_failure",
        "noisy": False,
    },
    {
        "id": "deployment-failed-prod",
        "type": "deployment_failed",
        "service": "checkout-api",
        "environment": "production",
        "severity": "high",
        "description": "New deployment failed its health check.",
        "cause": "deployment_health_check_failure",
        "noisy": False,
    },
    {
        "id": "database-issue",
        "type": "database_issue",
        "service": "payment-api",
        "environment": "production",
        "severity": "high",
        "description": "Database connection requests are timing out.",
        "cause": "database_connectivity",
        "noisy": False,
    },
    {
        "id": "queue-backlog",
        "type": "queue_backlog_high",
        "service": "notification-api",
        "environment": "production",
        "severity": "medium",
        "description": "Message queue backlog exceeded threshold.",
        "cause": "queue_backlog",
        "noisy": False,
        "metric": ("queue_depth", 12000, 5000, "messages"),
    },
    {
        "id": "network-issue",
        "type": "network_issue",
        "service": "gateway-api",
        "environment": "production",
        "severity": "high",
        "description": "Elevated network packet loss detected.",
        "cause": "network_degradation",
        "noisy": False,
        "metric": ("packet_loss", 8, 2, "percent"),
    },
]


def build_record(case):
    metric_data = case.get("metric")
    metric = None

    if metric_data:
        name, observed, threshold, unit = metric_data
        metric = {
            "name": name,
            "observed_value": observed,
            "threshold": threshold,
            "unit": unit,
        }

    payload = {
        "alert_id": str(
            uuid5(NAMESPACE_URL, f"incident-triage-eval:{case['id']}")
        ),
        "schema_version": "1.0",
        "alert_source": "Evaluation Dataset",
        "alert_type": case["type"],
        "service_name": case["service"],
        "environment": case["environment"],
        "resource_id": None,
        "severity": case["severity"],
        "description": case["description"],
        "observed_at": OBSERVED_AT,
        "metric": metric,
        "correlation_id": None,
    }

    alert = Alert.model_validate(payload)

    return {
        "case_id": case["id"],
        "alert": json.loads(alert.model_dump_json()),
        "expected_severity": case["severity"],
        "expected_cause": case["cause"],
        "is_noisy": case["noisy"],
    }


def main():
    records = [build_record(case) for case in CASES]
    OUTPUT.parent.mkdir(parents=True, exist_ok=True)
    OUTPUT.write_text(
        json.dumps(records, indent=2) + "\n",
        encoding="utf-8",
    )

    print(f"Generated {len(records)} incidents: {OUTPUT}")
    print("All alert payloads passed Pydantic validation.")


if __name__ == "__main__":
    main()
