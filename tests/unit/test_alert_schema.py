import pytest
from pydantic import ValidationError

from app.schemas.alert import Alert


def test_invalid_severity_is_rejected():
    payload = {
        "alert_id": "7f3c2b10-8d41-4e62-a9b5-1c6d8e0f1234",
        "schema_version": "1.0",
        "alert_source": "Azure Monitor",
        "alert_type": "cpu_high",
        "service_name": "payment-api",
        "environment": "production",
        "severity": "urgent",
        "description": "CPU utilization is unusually high.",
        "observed_at": "2026-12-23T10:00:00Z"
    }

    with pytest.raises(ValidationError):
        Alert.model_validate(payload)

def test_unknown_fields_are_rejected():
    payload = {
        "alert_id": "7f3c2b10-8d41-4e62-a9b5-1c6d8e0f1234",
        "schema_version": "1.0",
        "alert_source": "Azure Monitor",
        "alert_type": "cpu_high",
        "service_name": "payment-api",
        "environment": "production",
        "severity": "critical",
        "description": "CPU utilization is unusually high.",
        "observed_at": "2026-12-23T10:00:00Z",
        "unexpected_field": "should be rejected"
    }

    with pytest.raises(ValidationError):
        Alert.model_validate(payload)

def test_invalid_environment_is_rejected():
    payload = {
        "alert_id": "7f3c2b10-8d41-4e62-a9b5-1c6d8e0f1234",
        "schema_version": "1.0",
        "alert_source": "Azure Monitor",
        "alert_type": "cpu_high",
        "service_name": "payment-api",
        "environment": "testing",
        "severity": "critical",
        "description": "CPU utilization is unusually high.",
        "observed_at": "2026-12-23T10:00:00Z"
    }

    with pytest.raises(ValidationError):
        Alert.model_validate(payload)

def test_incomplete_metric_is_rejected():
    payload = {
        "alert_id": "7f3c2b10-8d41-4e62-a9b5-1c6d8e0f1234",
        "schema_version": "1.0",
        "alert_source": "Azure Monitor",
        "alert_type": "cpu_high",
        "service_name": "payment-api",
        "environment": "production",
        "severity": "critical",
        "description": "CPU utilization is unusually high.",
        "observed_at": "2026-12-23T10:00:00Z",
        "metric": {
            "name": "cpu_utilization",
            "observed_value": 96,
            "threshold": 85
        }
    }

    with pytest.raises(ValidationError):
        Alert.model_validate(payload)

def test_timestamp_without_timezone_is_rejected():
    payload = {
        "alert_id": "7f3c2b10-8d41-4e62-a9b5-1c6d8e0f1234",
        "schema_version": "1.0",
        "alert_source": "Azure Monitor",
        "alert_type": "cpu_high",
        "service_name": "payment-api",
        "environment": "production",
        "severity": "critical",
        "description": "CPU utilization is unusually high.",
        "observed_at": "2026-12-23T10:00:00"
    }

    with pytest.raises(ValidationError):
        Alert.model_validate(payload)

def test_non_utc_timestamp_is_rejected():
    payload = {
        "alert_id": "7f3c2b10-8d41-4e62-a9b5-1c6d8e0f1234",
        "schema_version": "1.0",
        "alert_source": "Azure Monitor",
        "alert_type": "cpu_high",
        "service_name": "payment-api",
        "environment": "production",
        "severity": "critical",
        "description": "CPU utilization is unusually high.",
        "observed_at": "2026-12-23T15:30:00+05:30"
    }

    with pytest.raises(ValidationError):
        Alert.model_validate(payload)

def test_invalid_alert_id_is_rejected():
    payload = {
        "alert_id": "not-a-valid-uuid",
        "schema_version": "1.0",
        "alert_source": "Azure Monitor",
        "alert_type": "cpu_high",
        "service_name": "payment-api",
        "environment": "production",
        "severity": "critical",
        "description": "CPU utilization is unusually high.",
        "observed_at": "2026-12-23T10:00:00Z"
    }

    with pytest.raises(ValidationError):
        Alert.model_validate(payload)

def test_unsupported_schema_version_is_rejected():
    payload = {
        "alert_id": "7f3c2b10-8d41-4e62-a9b5-1c6d8e0f1234",
        "schema_version": "2.0",
        "alert_source": "Azure Monitor",
        "alert_type": "cpu_high",
        "service_name": "payment-api",
        "environment": "production",
        "severity": "critical",
        "description": "CPU utilization is unusually high.",
        "observed_at": "2026-12-23T10:00:00Z"
    }

    with pytest.raises(ValidationError):
        Alert.model_validate(payload)

def test_empty_required_string_is_rejected():
    payload = {
        "alert_id": "7f3c2b10-8d41-4e62-a9b5-1c6d8e0f1234",
        "schema_version": "1.0",
        "alert_source": "",
        "alert_type": "cpu_high",
        "service_name": "payment-api",
        "environment": "production",
        "severity": "critical",
        "description": "CPU utilization is unusually high.",
        "observed_at": "2026-12-23T10:00:00Z"
    }

    with pytest.raises(ValidationError):
        Alert.model_validate(payload)

def test_invalid_alert_type_is_rejected():
    payload = {
        "alert_id": "7f3c2b10-8d41-4e62-a9b5-1c6d8e0f1234",
        "schema_version": "1.0",
        "alert_source": "Azure Monitor",
        "alert_type": "unknown_alert",
        "service_name": "payment-api",
        "environment": "production",
        "severity": "critical",
        "description": "CPU utilization is unusually high.",
        "observed_at": "2026-12-23T10:00:00Z"
    }

    with pytest.raises(ValidationError):
        Alert.model_validate(payload)