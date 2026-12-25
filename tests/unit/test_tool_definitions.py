import json

import pytest

from app.agent.tool_definitions import TOOL_DEFINITIONS
from app.schemas.diagnostic import DeploymentQuery, HealthQuery, LogQuery
from app.tools.diagnostics import (
    check_service_health,
    get_deployment_history,
    get_recent_logs,
)


def test_groq_tool_payload():
    tools = json.loads(json.dumps(TOOL_DEFINITIONS))
    assert len(tools) == 3
    for tool in tools:
        assert tool["type"] == "function"
        assert tool["function"]["description"].strip()


@pytest.mark.parametrize(
    ("handler", "query"),
    [
        (get_recent_logs, LogQuery),
        (get_deployment_history, DeploymentQuery),
        (check_service_health, HealthQuery),
    ],
)
def test_tool_matches_diagnostic_handler_and_query(handler, query):
    functions = [tool["function"] for tool in TOOL_DEFINITIONS]
    (function,) = [fn for fn in functions if fn["name"] == handler.__name__]
    assert function["parameters"] == query.model_json_schema()
