"""Incident-relative filtering with unchanged historical and evaluation inputs."""

import json
from datetime import timedelta
from pathlib import Path

import pytest

from app.agent.tool_executor import execute_tool
from app.schemas.alert import Alert
from app.tools import diagnostics
from app.tools.errors import DiagnosticToolError
from simulator.alert_simulator import generate_alerts

ALERT = generate_alerts(42)[0]
SERVICE = {"service_name": ALERT.service_name, "environment": ALERT.environment}
AT = ALERT.observed_at
SECOND = timedelta(seconds=1)


def test_log_window_inclusive_before_sort_and_limit(monkeypatch):
    start = AT - timedelta(minutes=7)
    log = diagnostics.MOCK_LOGS[0]
    times = [start - SECOND, AT + SECOND, start, AT]
    monkeypatch.setattr(
        diagnostics,
        "MOCK_LOGS",
        [log.model_copy(update={"timestamp": stamp}) for stamp in times],
    )
    args = {**SERVICE, "since_minutes": 7}
    logs = execute_tool("get_recent_logs", args, alert=ALERT)
    assert [entry["timestamp"] for entry in logs] == [
        "2026-12-23T18:30:00Z",
        "2026-12-23T18:23:00Z",
    ]
    limited = execute_tool("get_recent_logs", {**args, "limit": 1}, alert=ALERT)
    assert limited == logs[:1]


@pytest.mark.parametrize(
    "start,end,status",
    [
        (AT + SECOND, AT + 2 * SECOND, "failed"),
        (AT - SECOND, AT + SECOND, "failed"),
        (AT - SECOND, None, "running"),
        (AT - SECOND, None, "failed"),
        (AT + SECOND, AT, "failed"),
    ],
)
def test_unavailable_deployments_do_not_leak_outcomes(monkeypatch, start, end, status):
    deployment = diagnostics.MOCK_DEPLOYMENTS[0]
    hidden = deployment.model_copy(
        update={
            "started_at": start,
            "completed_at": end,
            "status": status,
            "summary": "future",
        }
    )
    known = deployment.model_copy(update={"completed_at": AT})
    monkeypatch.setattr(diagnostics, "MOCK_DEPLOYMENTS", [hidden, known])
    records = execute_tool(
        "get_deployment_history", {**SERVICE, "limit": 1}, alert=ALERT
    )
    assert records == [known.model_dump(mode="json")]


@pytest.mark.parametrize("delta", [SECOND, -timedelta(minutes=15) - SECOND])
def test_future_or_stale_health_is_unknown(monkeypatch, delta):
    sample = diagnostics.MOCK_HEALTH[0].model_copy(update={"checked_at": AT + delta})
    monkeypatch.setattr(diagnostics, "MOCK_HEALTH", [sample])
    result = execute_tool("check_service_health", SERVICE, alert=ALERT)
    assert result["status"] == "unknown"
    assert result["checks"] == []
    assert result["checked_at"] == "2026-12-23T18:30:00Z"


def test_latest_fresh_health_including_boundary(monkeypatch):
    health = diagnostics.MOCK_HEALTH[0]
    edge = health.model_copy(update={"checked_at": AT - timedelta(minutes=15)})
    future = health.model_copy(update={"checked_at": AT + SECOND})
    samples = [future, edge]
    monkeypatch.setattr(diagnostics, "MOCK_HEALTH", samples)
    assert execute_tool(
        "check_service_health", SERVICE, alert=ALERT
    ) == edge.model_dump(mode="json")
    samples.append(health)
    assert execute_tool(
        "check_service_health", SERVICE, alert=ALERT
    ) == health.model_dump(mode="json")


@pytest.mark.parametrize(
    "name", ["get_recent_logs", "get_deployment_history", "check_service_health"]
)
@pytest.mark.parametrize("field", ["as_of", "observed_at", "reference_time"])
def test_timestamp_override_rejected(name, field, monkeypatch):
    monkeypatch.setattr(diagnostics, name, lambda *a, **kw: pytest.fail("dispatched"))
    args = json.dumps({**SERVICE, field: "2026-12-24T00:00:00Z"})
    with pytest.raises(DiagnosticToolError) as exc:
        execute_tool(name, args, alert=ALERT)
    assert exc.value.code == "invalid_arguments"


def test_cpu_smoke_fixture_keeps_only_prior_deployment():
    path = Path("data/incidents/incident_001_cpu_spike.json")
    alert = Alert.model_validate_json(path.read_bytes())
    assert alert.observed_at == AT - timedelta(days=1)
    assert (
        execute_tool("get_recent_logs", {**SERVICE, "since_minutes": 1440}, alert=alert)
        == []
    )
    health = execute_tool("check_service_health", SERVICE, alert=alert)
    assert health["status"] == "unknown" and health["checks"] == []
    assert health["checked_at"] == "2026-12-22T18:30:00Z"
    deployments = execute_tool("get_deployment_history", SERVICE, alert=alert)
    assert [row["deployment_id"] for row in deployments] == ["deploy-payment-001"]
