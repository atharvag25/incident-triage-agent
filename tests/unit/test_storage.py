import sqlite3
from datetime import timedelta
from pathlib import Path

import pytest

from app.schemas.agent import TriageOutcome
from app.schemas.alert import Alert
from app.storage.repository import IncidentRepository
from app.storage.sqlite_repository import SQLiteIncidentRepository


def alert_fixture() -> Alert:
    return Alert.model_validate_json(
        Path("data/incidents/incident_001_cpu_spike.json").read_bytes()
    )


def outcome_fixture() -> TriageOutcome:
    return TriageOutcome(
        analysis=None,
        error=None,
        requires_human_review=True,
        review_reasons=["unknown_cause"],
        model_requests=2,
        tool_calls=0,
        tool_errors=[],
    )


def test_sqlite_repository_round_trips_validated_incident_and_review_status(tmp_path):
    repository: IncidentRepository = SQLiteIncidentRepository(
        tmp_path / "incidents.sqlite3"
    )
    alert = alert_fixture()
    outcome = outcome_fixture()

    saved = repository.save(alert, outcome)
    loaded = repository.get(alert.alert_id)

    assert loaded is not None
    assert loaded.alert == alert
    assert loaded.outcome == outcome
    assert loaded.outcome.requires_human_review is True
    assert loaded.saved_at.utcoffset() == timedelta(0)
    assert saved == loaded


def test_sqlite_repository_does_not_overwrite_existing_incident(tmp_path):
    repository = SQLiteIncidentRepository(tmp_path / "incidents.db")
    alert = alert_fixture()
    outcome = outcome_fixture()
    repository.save(alert, outcome)

    with pytest.raises(sqlite3.IntegrityError):
        repository.save(alert, outcome)

    assert repository.get(alert.alert_id).outcome == outcome


def test_sqlite_repository_deletes_only_requested_record(tmp_path):
    repository = SQLiteIncidentRepository(tmp_path / "incidents.db")
    alert = alert_fixture()
    repository.save(alert, outcome_fixture())

    assert repository.delete(alert.alert_id)
    assert repository.get(alert.alert_id) is None
    assert not repository.delete(alert.alert_id)
