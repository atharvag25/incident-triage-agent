import json
from unittest.mock import Mock

import pytest

from app.agent.tool_executor import execute_tool
from app.tools import diagnostics
from app.tools.errors import DiagnosticToolError
from simulator.alert_simulator import generate_alerts

ALERT = generate_alerts(42)[0]
SERVICE = {"service_name": "payment-api", "environment": "production"}


def test_logs_accept_json_and_apply_limit():
    args = json.dumps({**SERVICE, "limit": 1})
    logs = execute_tool("get_recent_logs", args, alert=ALERT)
    assert len(logs) == 1
    assert logs[0]["service_name"] == "payment-api"
    assert isinstance(logs[0]["timestamp"], str)
    json.dumps(logs)


def test_deployments_use_query_defaults():
    records = execute_tool("get_deployment_history", SERVICE, alert=ALERT)
    assert len(records) == 2
    assert records[0]["status"] == "failed"
    json.dumps(records)


def test_health_returns_nested_checks():
    health = execute_tool("check_service_health", SERVICE, alert=ALERT)
    assert health["status"] == "degraded"
    assert len(health["checks"]) == 2
    json.dumps(health)


@pytest.mark.parametrize(
    ("name", "arguments"),
    [
        ("get_recent_logs", "{"),
        ("get_recent_logs", "[]"),
        ("get_recent_logs", {"environment": "production"}),
        ("get_recent_logs", {**SERVICE, "since_minutes": 1441}),
        ("get_recent_logs", {**SERVICE, "limit": True}),
        ("get_deployment_history", {**SERVICE, "limit": 51}),
        ("check_service_health", {**SERVICE, "limit": 1}),
        ("check_service_health", {**SERVICE, "environment": "invalid"}),
    ],
)
def test_invalid_arguments_never_reach_handler(monkeypatch, name, arguments):
    handler = Mock()
    monkeypatch.setattr(diagnostics, name, handler)
    with pytest.raises(DiagnosticToolError) as exc:
        execute_tool(name, arguments, alert=ALERT)
    handler.assert_not_called()
    assert exc.value.tool_name == name
    assert exc.value.code == "invalid_arguments"
    assert exc.value.retryable is False


def test_unlisted_callable_is_rejected(monkeypatch):
    handler = Mock()
    monkeypatch.setattr(diagnostics, "other_tool", handler, raising=False)
    with pytest.raises(DiagnosticToolError) as exc:
        execute_tool("other_tool", SERVICE, alert=ALERT)
    handler.assert_not_called()
    assert exc.value.code == "unknown_tool"
    assert exc.value.retryable is False


def test_source_failure_preserves_retry_information(monkeypatch):
    monkeypatch.setattr(diagnostics, "MOCK_LOGS", None)
    with pytest.raises(DiagnosticToolError) as exc:
        execute_tool("get_recent_logs", SERVICE, alert=ALERT)
    assert exc.value.code == "diagnostic_source_unavailable"
    assert exc.value.retryable is True


@pytest.mark.parametrize(
    "name", ["get_recent_logs", "get_deployment_history", "check_service_health"]
)
@pytest.mark.parametrize(
    "change", [{"service_name": "other"}, {"environment": "staging"}]
)
def test_scope_violation_blocks_handler(monkeypatch, name, change):
    handler = Mock()
    monkeypatch.setattr(diagnostics, name, handler)
    with pytest.raises(DiagnosticToolError) as exc:
        execute_tool(name, json.dumps({**SERVICE, **change}), alert=ALERT)
    assert exc.value.code == "scope_mismatch"
    assert not exc.value.retryable
    handler.assert_not_called()


def test_log_filters_preserved(monkeypatch):
    handler = Mock(return_value=[])
    monkeypatch.setattr(diagnostics, "get_recent_logs", handler)
    args = {**SERVICE, "limit": 2, "since_minutes": 17}
    execute_tool("get_recent_logs", args, alert=ALERT)
    assert handler.call_args.args[0].model_dump(mode="json") == args
