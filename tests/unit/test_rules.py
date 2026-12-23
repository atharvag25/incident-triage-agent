from app.agent.rules import classify_alert
from simulator.alert_simulator import generate_alerts


def test_classifier_returns_result_for_all_simulated_alerts():
    alerts = generate_alerts(42)

    results = [classify_alert(alert) for alert in alerts]

    assert len(results) == 4
    assert all(result.requires_human_review for result in results)
    assert all(result.likely_cause for result in results)
    assert all(result.recommended_actions for result in results)


def test_cpu_alert_with_degradation_note_is_identified_as_transient():
    alerts = generate_alerts(42)
    result = classify_alert(alerts[3])

    assert "Transient CPU spike" in result.likely_cause


def test_failed_deployment_is_diagnosed():
    alerts = generate_alerts(42)
    result = classify_alert(alerts[1])

    assert "deployment failed" in result.likely_cause.lower()


def test_database_issue_is_diagnosed():
    alerts = generate_alerts(42)
    result = classify_alert(alerts[2])

    assert "database" in result.likely_cause.lower()


def test_severity_is_preserved_from_source_alert():
    alerts = generate_alerts(42)

    for alert in alerts:
        result = classify_alert(alert)
        assert result.assessed_severity == alert.severity
