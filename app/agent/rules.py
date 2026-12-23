
from app.schemas.alert import Alert, AlertType
from app.schemas.triage import TriageResult


def classify_alert(alert: Alert) -> TriageResult:
    evidence = [alert.description]

    if alert.metric is not None:
        evidence.append(
            f"{alert.metric.name}: {alert.metric.observed_value} "
            f"{alert.metric.unit}; threshold: "
            f"{alert.metric.threshold} {alert.metric.unit}"
        )

    description = alert.description.lower()

    if alert.alert_type == AlertType.CPU_HIGH:
        if "without service degradation" in description:
            cause = "Transient CPU spike without reported service degradation."
            actions = [
                "Review CPU utilization over time.",
                "Correlate CPU usage with request volume.",
                "Inspect recent logs for errors or performance warnings.",
            ]
        else:
            cause = "Elevated CPU utilization may indicate resource saturation."
            actions = [
                "Review CPU utilization trends.",
                "Inspect recent application logs.",
                "Check whether request volume or background workload increased.",
            ]

    elif alert.alert_type == AlertType.MEMORY_HIGH:
        cause = "Memory pressure may indicate excessive memory consumption."
        actions = [
            "Review memory utilization trends.",
            "Inspect application logs for memory errors.",
            "Check for abnormal memory growth.",
        ]

    elif alert.alert_type == AlertType.DISK_USAGE_HIGH:
        cause = "Disk capacity pressure may be limiting service operation."
        actions = [
            "Review disk utilization and available capacity.",
            "Identify unusually large files or logs.",
            "Check disk growth trends.",
        ]

    elif alert.alert_type == AlertType.LATENCY_HIGH:
        cause = "Elevated request latency."
        actions = [
            "Review request latency trends.",
            "Inspect slow request and dependency logs.",
            "Check database and downstream service response times.",
        ]

    elif alert.alert_type == AlertType.ERROR_RATE_HIGH:
        cause = "Elevated application error rate."
        actions = [
            "Review application errors and exception logs.",
            "Identify affected endpoints.",
            "Correlate errors with recent deployments.",
        ]

    elif alert.alert_type == AlertType.SERVICE_UNAVAILABLE:
        cause = "Service unavailable."
        actions = [
            "Check service health and availability.",
            "Inspect startup and application logs.",
            "Review recent deployment and infrastructure changes.",
        ]

    elif alert.alert_type == AlertType.DEPLOYMENT_FAILED:
        if "health check" in description:
            cause = "Deployment failed during health check."
            actions = [
                "Inspect deployment health-check results.",
                "Review application readiness and liveness checks.",
                "Compare the release with the previous successful version.",
            ]
        else:
            cause = "Application deployment failed during startup."
            actions = [
                "Inspect the failed deployment logs.",
                "Compare the failed release with the previous successful version.",
                "Check service health and startup errors.",
            ]

    elif alert.alert_type == AlertType.DATABASE_ISSUE:
        cause = "Database connectivity or connection pool issue."
        actions = [
            "Inspect database-related application logs.",
            "Review database connection pool utilization.",
            "Check database service health and connectivity.",
        ]

    elif alert.alert_type == AlertType.QUEUE_BACKLOG_HIGH:
        cause = "Queue backlog."
        actions = [
            "Review queue depth and message age.",
            "Inspect consumer processing errors.",
            "Check consumer throughput and availability.",
        ]

    elif alert.alert_type == AlertType.NETWORK_ISSUE:
        cause = "Network degradation."
        actions = [
            "Inspect network connectivity and latency.",
            "Review network-related errors.",
            "Check affected dependencies and endpoints.",
        ]

    else:
        cause = (
            f"An issue related to alert type "
            f"'{alert.alert_type.value}' was reported."
        )
        actions = [
            "Inspect recent service logs.",
            "Review service health.",
            "Gather additional diagnostic evidence before determining root cause.",
        ]

    return TriageResult(
        alert_id=alert.alert_id,
        assessed_severity=alert.severity,
        severity_basis="Preserved from the source alert; not independently predicted.",
        likely_cause=cause,
        evidence=evidence,
        recommended_actions=actions,
        requires_human_review=True,
    )
