
import json
from pathlib import Path

from app.schemas.alert import Alert

INCIDENTS_DIR = Path("data/incidents")


def test_all_incident_fixtures_are_valid():
    incident_files = sorted(INCIDENTS_DIR.glob("*.json"))

    assert len(incident_files) == 5, "Expected exactly 5 incident fixtures"

    for incident_file in incident_files:
        with incident_file.open(encoding="utf-8") as file:
            payload = json.load(file)

        alert = Alert.model_validate(payload)

        assert alert.alert_id is not None
