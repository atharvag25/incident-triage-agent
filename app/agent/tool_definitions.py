"""Diagnostic tools for the Groq chat completions tools parameter."""

from groq.types.chat.chat_completion_tool_param import ChatCompletionToolParam

from app.schemas.diagnostic import (
    DeploymentQuery,
    DiagnosticQuery,
    HealthQuery,
    LogQuery,
)


def _tool(
    name: str, description: str, query: type[DiagnosticQuery]
) -> ChatCompletionToolParam:
    return {
        "type": "function",
        "function": {
            "name": name,
            "description": description,
            "parameters": query.model_json_schema(),
        },
    }


TOOL_DEFINITIONS = [
    _tool(
        "get_recent_logs",
        "Retrieve service logs up to the alert time, newest first. "
        "since_minutes sets the lookback from the alert.",
        LogQuery,
    ),
    _tool(
        "get_deployment_history",
        "List deployments completed by the alert time, newest start first.",
        DeploymentQuery,
    ),
    _tool(
        "check_service_health",
        "Retrieve the latest health snapshot within 15 minutes before or at "
        "the alert time. Unknown means no usable health evidence.",
        HealthQuery,
    ),
]
