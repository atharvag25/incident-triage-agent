import json
from types import SimpleNamespace
from unittest.mock import Mock

import pytest
from groq.types.chat.chat_completion import Choice

from app.schemas.agent import FailureDetails, TriageOutcome
from app.schemas.alert import Alert
from eval import run_agent
from eval.run_baseline import DATASET, REPORT


def response(content):
    choice = Choice.model_validate(
        {
            "index": 0,
            "finish_reason": "stop",
            "message": {"role": "assistant", "content": content},
        }
    )
    return SimpleNamespace(choices=[choice])


def test_mocked_comparison_preserves_inputs_and_counts_failures():
    dataset, baseline = DATASET.read_bytes(), REPORT.read_bytes()
    client = Mock()
    client.with_options.return_value = client
    create = client.chat.completions.create
    answer = {
        "likely_cause": None,
        "confidence": "low",
        "evidence": [],
        "recommended_actions": ["Inspect service"],
        "reasoning_summary": "No data",
    }
    create.side_effect = [
        response(json.dumps({**answer, "likely_cause": "CPU saturation"})),
        response(json.dumps({**answer, "likely_cause": "CPU saturation"})),
        response("invalid"),
        response("invalid"),
        TimeoutError("private"),
        *[response(json.dumps(answer)) for _ in range(18)],
    ]
    report = run_agent.evaluate(client, "mock-only")
    assert report["total_cases"] == 12
    assert report["model_requests"] == 23
    assert report["baseline_matches"] == 12
    assert report["agent_accuracy"] == 1 / 12
    assert report["successful_analyses"] == 10
    assert report["errors"] == 2 and report["validation_failures"] == 1
    assert report["unknown"] == 9 and report["escalations"] == 12
    assert report["suppression"] == "not_measured"
    assert report["tool_calls"] == 0
    assert report["status"] == "completed" and report["cases_completed"] == 12
    assert report["valid_structured_responses"] == 10
    assert report["per_case_results"][0]["confidence"] == "low"
    assert report["per_case_results"][2]["confidence"] is None
    assert report["diagnostic_coverage_groups"]["with_diagnostic_records"][
        "accuracy_denominator"
    ] == 5
    assert report["diagnostic_coverage_groups"][
        "without_useful_diagnostic_records"
    ]["accuracy_denominator"] == 7
    assert "private" not in json.dumps(report)
    records = json.loads(dataset)
    alert_payloads = {
        Alert.model_validate(case["alert"]).model_dump_json() for case in records
    }
    for request in create.call_args_list:
        messages = request.kwargs["messages"]
        assert "expected_cause" not in json.dumps(messages)
        assert any(
            message.get("role") == "user"
            and message.get("content") in alert_payloads
            for message in messages
        )
    assert (dataset, baseline) == (DATASET.read_bytes(), REPORT.read_bytes())


def test_rate_limit_stops_without_retrying_or_scoring_partial_set(monkeypatch):
    outcome = TriageOutcome(
        analysis=None,
        error="rate_limited",
        requires_human_review=True,
        review_reasons=["rate_limited"],
        model_requests=1,
        tool_calls=0,
        tool_errors=[],
        failure=FailureDetails(
            request_number=1, stage="provider_http", http_status=429
        ),
    )
    run = Mock(return_value=outcome)
    monkeypatch.setattr(run_agent, "run_triage", run)
    checkpoints = []

    report = run_agent.evaluate(
        Mock(), "mock-only", on_case=checkpoints.append
    )

    assert run.call_count == 1
    assert len(checkpoints) == 1
    assert report["status"] == "stopped_rate_limit"
    assert report["cases_completed"] == 1
    assert report["agent_accuracy"] is None
    assert report["model_requests"] == 1
    assert report["provider_failures"] == 1


@pytest.mark.parametrize(
    "text,label",
    [
        ("DATABASE connection timeout.", "database_connectivity"),
        ("Packet-loss detected", "network_degradation"),
        ("CPU saturation or memory pressure", "unclassified"),
        (None, "unknown"),
    ],
)
def test_normalization(text, label):
    assert run_agent.normalize_prediction(text) == label


def test_live_evaluation_requires_explicit_flag(monkeypatch):
    configure = Mock()
    monkeypatch.setattr(run_agent, "configured_client", configure)
    with pytest.raises(SystemExit) as exc:
        run_agent.main([])
    assert exc.value.code == 2
    configure.assert_not_called()


def test_changed_labels_stop_before_requests(tmp_path, monkeypatch):
    records = json.loads(DATASET.read_bytes())
    records[0]["expected_cause"] = "different"
    path = tmp_path / "cases.json"
    path.write_text(json.dumps(records), encoding="utf-8")
    monkeypatch.setattr(run_agent, "DATASET", path)
    client = Mock()
    with pytest.raises(ValueError):
        run_agent.evaluate(client, "mock-only")
    assert not client.mock_calls
