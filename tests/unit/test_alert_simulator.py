import pytest
from pydantic import ValidationError

from app.schemas.alert import Alert
from simulator.alert_simulator import generate_alerts


def test_generate_alerts_returns_four_valid_alerts():
    alerts = generate_alerts(42)

    assert len(alerts) == 4
    assert len({alert.alert_id for alert in alerts}) == 4


def test_generate_alerts_are_reproducible():
    first = generate_alerts(42)
    second = generate_alerts(42)

    assert first == second


def test_generate_alerts_cover_required_scenarios():
    alerts = generate_alerts(42)

    alert_types = {alert.alert_type.value for alert in alerts}

    assert "cpu_high" in alert_types
    assert "deployment_failed" in alert_types
    assert "database_issue" in alert_types


def test_invalid_severity_is_rejected():
    payload = generate_alerts(42)[0].model_dump(mode="json")
    payload["severity"] = "urgent"

    with pytest.raises(ValidationError):
        Alert.model_validate(payload)