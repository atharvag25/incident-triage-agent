"""Validate and execute allowlisted diagnostic tool calls."""

import json
from typing import TypeVar

from app.schemas.alert import Alert
from app.schemas.diagnostic import (
    DeploymentQuery,
    DiagnosticQuery,
    HealthQuery,
    LogQuery,
)
from app.tools import diagnostics
from app.tools.errors import DiagnosticToolError

_Query = TypeVar("_Query", bound=DiagnosticQuery)


def _validate(
    name: str, arguments: str | dict[str, object], schema: type[_Query], alert: Alert
) -> _Query:
    try:
        # Strict JSON accepts environment strings but rejects booleans as limits.
        payload = json.dumps(arguments) if isinstance(arguments, dict) else arguments
        query = schema.model_validate_json(payload, strict=True)
    except (TypeError, ValueError, RecursionError):
        raise DiagnosticToolError(
            name,
            "Invalid diagnostic tool arguments.",
            code="invalid_arguments",
            retryable=False,
        ) from None

    if (query.service_name, query.environment) != (
        alert.service_name,
        alert.environment,
    ):
        raise DiagnosticToolError(
            name, "Outside alert scope.", code="scope_mismatch", retryable=False
        )
    return query


def execute_tool(
    tool_name: str, arguments: str | dict[str, object], *, alert: Alert
) -> dict[str, object] | list[dict[str, object]]:
    """Return JSON-ready results or raise DiagnosticToolError on failure."""
    match tool_name:
        case "get_recent_logs":
            logs = diagnostics.get_recent_logs(
                _validate(tool_name, arguments, LogQuery, alert),
                as_of=alert.observed_at,
            )
            return [log.model_dump(mode="json") for log in logs]
        case "get_deployment_history":
            deployments = diagnostics.get_deployment_history(
                _validate(tool_name, arguments, DeploymentQuery, alert),
                as_of=alert.observed_at,
            )
            return [record.model_dump(mode="json") for record in deployments]
        case "check_service_health":
            health = diagnostics.check_service_health(
                _validate(tool_name, arguments, HealthQuery, alert),
                as_of=alert.observed_at,
            )
            return health.model_dump(mode="json")
        case _:
            raise DiagnosticToolError(
                tool_name,
                "Unknown diagnostic tool.",
                code="unknown_tool",
                retryable=False,
            )
