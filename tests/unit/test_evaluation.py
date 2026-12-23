import json

from app.agent.rules import classify_alert
from app.schemas.alert import Alert
from eval.run_baseline import DATASET, normalize_cause


def test_all_evaluation_cases_match_expected_causes():
    records = json.loads(DATASET.read_text(encoding="utf-8"))

    assert len(records) == 12

    for record in records:
        alert = Alert.model_validate(record["alert"])
        result = classify_alert(alert)

        assert normalize_cause(result.likely_cause) == (
            record["expected_cause"]
        )


def test_all_evaluation_cases_require_human_review():
    records = json.loads(DATASET.read_text(encoding="utf-8"))

    for record in records:
        alert = Alert.model_validate(record["alert"])
        result = classify_alert(alert)

        assert result.requires_human_review is True


def test_unknown_cause_is_unclassified():
    assert normalize_cause("Unknown diagnostic result") == "unclassified"
