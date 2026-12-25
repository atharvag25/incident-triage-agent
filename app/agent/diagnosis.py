import re

_ALIASES = {
    "resource_saturation": ("cpu saturation", "high cpu utilization", "cpu overload"),
    "transient_cpu_spike": ("brief cpu spike", "temporary cpu spike"),
    "memory_pressure": ("memory exhaustion", "high memory usage"),
    "disk_capacity_pressure": ("disk full", "low disk space", "disk space exhaustion"),
    "request_latency": ("high latency", "slow response time"),
    "elevated_error_rate": ("application error rate", "high error rate"),
    "service_unavailable": ("service outage", "service down", "service unavailability"),
    "deployment_health_check_failure": (
        "deployment failed during health check",
        "failed readiness probe",
    ),
    "deployment_startup_failure": (
        "deployment failed during startup",
        "application startup failure",
    ),
    "database_connectivity": (
        "database timeout",
        "database connection timeout",
        "connection pool exhaustion",
    ),
    "queue_backlog": ("message backlog", "queue buildup"),
    "network_degradation": ("packet loss", "network congestion"),
}


def normalize_diagnosis(cause: str | None) -> str:
    if cause is None:
        return "unknown"
    text = " " + " ".join(re.findall("[a-z0-9]+", cause.lower())) + " "
    matches = [
        label
        for label, aliases in _ALIASES.items()
        if any(f" {phrase} " in text for phrase in (label.replace("_", " "), *aliases))
    ]
    return matches[0] if len(matches) == 1 else "unclassified"
