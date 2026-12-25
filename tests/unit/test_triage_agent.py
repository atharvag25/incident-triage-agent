import json
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock

import httpx
import pytest
from groq import (
    APIConnectionError,
    APIResponseValidationError,
    APITimeoutError,
    BadRequestError,
    Groq,
    GroqError,
    RateLimitError,
)
from groq.types.chat.chat_completion import Choice

from app.agent.rules import classify_alert
from app.agent.tool_definitions import TOOL_DEFINITIONS
from app.agent.triage_agent import TriageAgentError, run_triage, triage_alert
from app.rag.retrieval import RunbookRetrievalError
from app.schemas.agent import AgentAnalysis
from app.schemas.alert import Alert, AlertType
from app.tools.errors import DiagnosticToolError
from simulator.alert_simulator import generate_alerts

ALERT = generate_alerts(42)[0]
ANALYSIS = AgentAnalysis(
    likely_cause=None,
    confidence="low",
    evidence=["Elevated CPU"],
    recommended_actions=["Review service logs"],
    reasoning_summary="No confirmed cause.",
)
ARGS = json.dumps({"service_name": "payment-api", "environment": "production"})


def tool(call_id, name="check_service_health", arguments=ARGS):
    return {
        "id": call_id,
        "type": "function",
        "function": {"name": name, "arguments": arguments},
    }


def reply(*calls, content=None, reason=None):
    choice = Choice.model_validate(
        {
            "index": 0,
            "finish_reason": reason or ("tool_calls" if calls else "stop"),
            "message": {
                "role": "assistant",
                "content": content,
                "tool_calls": list(calls) or None,
            },
        }
    )
    return SimpleNamespace(choices=[choice])


@pytest.fixture
def client():
    client = Mock()
    client.with_options.return_value = client
    return client


def test_direct_analysis(client):
    create = client.chat.completions.create
    create.return_value = reply(content=ANALYSIS.model_dump_json())
    assert triage_alert(ALERT, client=client, model="test") == ANALYSIS
    assert create.call_count == 2
    diagnostic, finalization = [call.kwargs for call in create.call_args_list]
    client.with_options.assert_called_once_with(max_retries=0)
    assert diagnostic["timeout"] == finalization["timeout"] == 30.0
    assert diagnostic["model"] == finalization["model"] == "test"
    assert diagnostic["tools"] == TOOL_DEFINITIONS
    assert diagnostic["tool_choice"] == "auto"
    assert "response_format" not in diagnostic
    assert "tools" not in finalization and "tool_choice" not in finalization
    response_format = finalization["response_format"]
    assert response_format["type"] == "json_schema"
    assert response_format["json_schema"]["strict"] is True
    schema = response_format["json_schema"]["schema"]
    assert schema["required"] == [
        "likely_cause",
        "confidence",
        "evidence",
        "recommended_actions",
        "reasoning_summary",
    ]
    assert set(schema["properties"]) == set(schema["required"])
    assert schema["additionalProperties"] is False
    assert schema["properties"]["likely_cause"]["anyOf"] == [
        {"type": "string"},
        {"type": "null"},
    ]
    assert diagnostic["messages"][1]["content"] == ALERT.model_dump_json()


def test_parallel_calls_and_followup_preserve_history(client):
    create = client.chat.completions.create
    batch = [tool("a"), tool("b", "get_recent_logs")]
    create.side_effect = [
        reply(*batch),
        reply(tool("c", "get_deployment_history")),
        reply(content=ANALYSIS.model_dump_json()),
    ]
    result = triage_alert(ALERT, client=client, model="test", max_tool_calls=3)
    assert result == ANALYSIS
    first, second, last = [call.kwargs for call in create.call_args_list]
    assert len(first["messages"]) == 2
    assert second["tool_choice"] == "auto"
    assert "tools" not in last and "tool_choice" not in last
    assert last["response_format"]["json_schema"]["strict"] is True
    history = last["messages"]
    assert history[:5] == second["messages"]
    assert history[2] == {"role": "assistant", "tool_calls": batch}
    results = [msg for msg in history if msg["role"] == "tool"]
    assert [msg["tool_call_id"] for msg in results] == ["a", "b", "c"]
    assert json.loads(results[0]["content"])["status"] == "degraded"
    assert "timestamp" in json.loads(results[1]["content"])[0]
    assert "deployment_id" in json.loads(results[2]["content"])[0]


def test_tool_error_is_sanitized_and_counts_toward_budget(client, monkeypatch):
    execute = Mock(side_effect=DiagnosticToolError("check_service_health", "private"))
    monkeypatch.setattr("app.agent.triage_agent.execute_tool", execute)
    create = client.chat.completions.create
    create.side_effect = [reply(tool("a")), reply(content=ANALYSIS.model_dump_json())]
    triage_alert(ALERT, client=client, model="test", max_tool_calls=1)
    execute.assert_called_once_with("check_service_health", ARGS, alert=ALERT)
    assert create.call_count == 2
    finalization = create.call_args.kwargs
    assert "tools" not in finalization and "tool_choice" not in finalization
    tool_result = next(
        message for message in finalization["messages"] if message["role"] == "tool"
    )
    assert json.loads(tool_result["content"]) == {
        "error": "diagnostic_source_unavailable",
        "retryable": True,
    }


def test_tool_budget_cannot_be_increased(client):
    with pytest.raises(ValueError, match="between 0 and 6"):
        triage_alert(ALERT, client=client, model="test", max_tool_calls=7)
    client.chat.completions.create.assert_not_called()


def test_all_six_tool_attempts_reserve_the_seventh_request_for_finalization(client):
    create = client.chat.completions.create
    create.side_effect = [
        *[reply(tool(str(index))) for index in range(6)],
        reply(content=ANALYSIS.model_dump_json()),
    ]
    triage_alert(ALERT, client=client, model="test")
    assert create.call_count == 7
    requests = [call.kwargs for call in create.call_args_list]
    assert all(request["tools"] == TOOL_DEFINITIONS for request in requests[:6])
    assert all("response_format" not in request for request in requests[:6])
    assert "tools" not in requests[6] and "tool_choice" not in requests[6]
    assert requests[6]["response_format"]["json_schema"]["strict"] is True


def test_finalization_provider_rejection_fails_safely(client):
    failure = BadRequestError(
        "private body",
        response=httpx.Response(400, request=REQUEST),
        body={"code": "json_validate_failed", "message": "private body"},
    )
    client.chat.completions.create.side_effect = failure
    result = run_triage(
        ALERT, client=client, model="openai/gpt-oss-20b", max_tool_calls=0
    )
    request = client.chat.completions.create.call_args.kwargs
    assert "tools" not in request and "tool_choice" not in request
    assert request["response_format"]["json_schema"]["strict"] is True
    assert result.error == "model_request_failed"
    assert result.failure.request_number == 1
    assert result.failure.stage == "provider_http"
    assert result.failure.provider_code == "json_validate_failed"
    assert result.requires_human_review
    assert "private" not in result.model_dump_json()


def test_oversized_batch_is_rejected_before_dispatch(client, monkeypatch):
    execute = Mock()
    monkeypatch.setattr("app.agent.triage_agent.execute_tool", execute)
    client.chat.completions.create.return_value = reply(tool("a"), tool("b"))
    with pytest.raises(TriageAgentError, match="budget"):
        triage_alert(ALERT, client=client, model="test", max_tool_calls=1)
    execute.assert_not_called()


@pytest.mark.parametrize(
    "response",
    [
        SimpleNamespace(choices=[]),
        reply(),
        reply(content="not JSON"),
        reply(content="{}"),
        reply(reason="tool_calls"),
        reply(content=ANALYSIS.model_dump_json(), reason="length"),
    ],
)
def test_unusable_response_fails_without_repair_requests(client, response):
    client.chat.completions.create.return_value = response
    with pytest.raises(TriageAgentError):
        triage_alert(ALERT, client=client, model="test")
    choice = response.choices[0] if response.choices else None
    expected_requests = (
        2
        if choice and choice.finish_reason == "stop" and not choice.message.tool_calls
        else 1
    )
    assert client.chat.completions.create.call_count == expected_requests


def test_negative_budget_rejected_before_request(client):
    with pytest.raises(ValueError):
        triage_alert(ALERT, client=client, model="test", max_tool_calls=-1)
    client.chat.completions.create.assert_not_called()


REQUEST = httpx.Request("POST", "https://example.invalid")


@pytest.mark.parametrize(
    "failure, code",
    [
        (APITimeoutError(REQUEST), "model_timeout"),
        (APIConnectionError(request=REQUEST), "connection_failed"),
        (
            RateLimitError(
                "private", response=httpx.Response(429, request=REQUEST), body=None
            ),
            "rate_limited",
        ),
        (GroqError("private"), "model_request_failed"),
    ],
)
def test_provider_failure_is_bounded_and_safe(client, failure, code):
    client.chat.completions.create.side_effect = failure
    with pytest.raises(TriageAgentError) as exc:
        triage_alert(ALERT, client=client, model="test")
    assert str(exc.value) == code
    client.chat.completions.create.assert_called_once()


def test_duplicate_call_ids_rejected_before_dispatch(client, monkeypatch):
    execute = Mock()
    monkeypatch.setattr("app.agent.triage_agent.execute_tool", execute)
    client.chat.completions.create.return_value = reply(tool("a"), tool("a"))
    with pytest.raises(TriageAgentError, match="invalid_tool_call_id"):
        triage_alert(ALERT, client=client, model="test")
    execute.assert_not_called()


def test_malformed_arguments_are_sanitized(client):
    create = client.chat.completions.create
    create.side_effect = [
        reply(tool("a", arguments="{private")),
        reply(content=ANALYSIS.model_dump_json()),
        reply(content=ANALYSIS.model_dump_json()),
    ]
    triage_alert(ALERT, client=client, model="test")
    tool_result = next(
        message
        for message in create.call_args.kwargs["messages"]
        if message["role"] == "tool"
    )
    assert json.loads(tool_result["content"]) == {
        "error": "invalid_arguments",
        "retryable": False,
    }


def confident(**updates):
    return reply(
        content=json.dumps(
            {
                **ANALYSIS.model_dump(),
                "likely_cause": "Resource saturation",
                "confidence": "high",
                **updates,
            }
        )
    )


@pytest.mark.parametrize(
    "updates,reason",
    [
        ({"likely_cause": None}, "unknown_cause"),
        ({"confidence": "low"}, "low_confidence"),
        ({"evidence": []}, "insufficient_evidence"),
        ({"requires_human_review": False}, "invalid_analysis"),
        ({"approved": True}, "invalid_analysis"),
        ({"reasoning_summary": "   "}, "invalid_analysis"),
        ({"recommended_actions": ["..."]}, "invalid_analysis"),
        ({"evidence": ["N/A"]}, "invalid_analysis"),
        ({"likely_cause": "  "}, "invalid_analysis"),
    ],
)
def test_review_policy_cannot_be_overridden(client, updates, reason):
    client.chat.completions.create.side_effect = [
        reply(tool("a")),
        confident(**updates),
        confident(**updates),
    ]
    result = run_triage(ALERT, client=client, model="test")
    assert result.requires_human_review
    assert reason in result.review_reasons


def test_supported_analysis_is_advisory(client):
    baseline_cause = classify_alert(ALERT).likely_cause
    client.chat.completions.create.side_effect = [
        reply(tool("a")),
        confident(likely_cause=baseline_cause),
        confident(likely_cause=baseline_cause),
    ]
    result = run_triage(ALERT, client=client, model="test")
    assert not result.requires_human_review
    assert result.review_reasons == []
    assert result.model_requests == 3 and result.tool_calls == 1
    assert "approved" not in result.model_dump()


@pytest.mark.parametrize(
    "alert_type,cause",
    [
        (AlertType.CPU_HIGH, "Database contention causing high CPU usage"),
        (
            AlertType.MEMORY_HIGH,
            "Database connectivity issue causing memory pressure",
        ),
    ],
)
def test_cross_signal_diagnosis_requires_review(client, alert_type, cause):
    alert = ALERT.model_copy(update={"alert_type": alert_type})
    answer = confident(likely_cause=cause, evidence=["The alert metric is elevated."])
    client.chat.completions.create.side_effect = [
        reply(tool("a", "get_recent_logs")),
        answer,
        answer,
    ]

    result = run_triage(alert, client=client, model="test")

    assert result.analysis is not None
    assert result.requires_human_review
    assert result.review_reasons == ["diagnosis_mismatch"]


def test_retrieved_runbook_sources_are_exposed_and_valid_citations_are_accepted(
    client, monkeypatch
):
    alert = Alert.model_validate_json(
        Path("data/incidents/incident_001_cpu_spike.json").read_bytes()
    )
    monkeypatch.setattr(
        "app.agent.triage_agent.execute_tool",
        Mock(return_value=[{"message": "CPU utilization is elevated."}]),
    )
    answer = confident(
        recommended_actions=[
            "Compare CPU utilization with request volume and background workload. "
            "[runbook-cpu-high-v1]"
        ]
    )
    client.chat.completions.create.side_effect = [
        reply(tool("a", "get_recent_logs")),
        answer,
        answer,
    ]

    result = run_triage(alert, client=client, model="test")

    assert result.runbook_sources
    assert "runbook-cpu-high-v1" in {
        source.source_id for source in result.runbook_sources
    }
    assert "invalid_runbook_source" not in result.review_reasons
    assert "runbook-cpu-high-v1" in client.chat.completions.create.call_args_list[
        0
    ].kwargs["messages"][0]["content"]


def test_citation_cannot_attach_runbook_to_unlisted_recommendation(client, monkeypatch):
    monkeypatch.setattr(
        "app.agent.triage_agent.execute_tool",
        Mock(return_value=[{"message": "CPU utilization is elevated."}]),
    )
    answer = confident(
        recommended_actions=["Restart the production service [runbook-cpu-high-v1]"]
    )
    client.chat.completions.create.side_effect = [
        reply(tool("a", "get_recent_logs")),
        answer,
        answer,
    ]

    result = run_triage(ALERT, client=client, model="test")

    assert result.requires_human_review
    assert "invalid_runbook_source" in result.review_reasons


def test_unretrieved_runbook_source_requires_review(client, monkeypatch):
    monkeypatch.setattr(
        "app.agent.triage_agent.execute_tool",
        Mock(return_value=[{"message": "CPU utilization is elevated."}]),
    )
    answer = confident(
        recommended_actions=["Follow this procedure [runbook-not-retrieved-v9]"]
    )
    client.chat.completions.create.side_effect = [
        reply(tool("a", "get_recent_logs")),
        answer,
        answer,
    ]

    result = run_triage(ALERT, client=client, model="test")

    assert result.requires_human_review
    assert "invalid_runbook_source" in result.review_reasons


def test_runbook_corpus_failure_fails_closed_without_model_request(client, monkeypatch):
    monkeypatch.setattr(
        "app.agent.triage_agent.retrieve_runbooks",
        Mock(side_effect=RunbookRetrievalError("private")),
    )

    result = run_triage(ALERT, client=client, model="test")

    assert result.error == "runbook_retrieval_failed"
    assert result.failure.stage == "runbook_retrieval"
    assert result.requires_human_review
    client.chat.completions.create.assert_not_called()


def test_cpu_abstention_is_valid_and_escalates(client):
    alert = Alert.model_validate_json(
        Path("data/incidents/incident_001_cpu_spike.json").read_bytes()
    )
    answer = {
        "likely_cause": None,
        "confidence": "low",
        "evidence": ["CPU utilization reached 96%, exceeding 85%."],
        "recommended_actions": ["Inspect process metrics around 18:30 UTC."],
        "reasoning_summary": "No contemporaneous records explain the CPU increase.",
    }
    create = client.chat.completions.create
    create.side_effect = [
        reply(tool("a", "get_recent_logs")),
        reply(content=json.dumps(answer)),
        reply(content=json.dumps(answer)),
    ]
    result = run_triage(alert, client=client, model="test")
    assert result.analysis.model_dump() == answer
    assert result.failure is None and result.requires_human_review
    assert {"unknown_cause", "low_confidence", "insufficient_evidence"} <= set(
        result.review_reasons
    )
    assert '"likely_cause":null' in create.call_args.kwargs["messages"][0]["content"]
    assert "tools" not in create.call_args.kwargs
    assert create.call_args.kwargs["response_format"]["json_schema"]["strict"]


def test_validation_metadata_hides_inputs_and_extra_field_names(client):
    client.chat.completions.create.return_value = confident(
        evidence=["N/A"], confidence="private", private_field="private"
    )
    result = run_triage(ALERT, client=client, model="test")
    assert result.review_reasons == ["invalid_analysis"]
    assert result.failure.validation.model_dump() == {
        "count": 3,
        "fields": ["confidence", "evidence"],
        "types": ["extra_forbidden", "literal_error", "value_error"],
    }
    assert "private" not in result.model_dump_json()
    assert "N/A" not in result.model_dump_json()


def test_partial_abstention_reports_both_missing_fields(client):
    partial = {"likely_cause": None, "confidence": "low", "evidence": ["CPU high"]}
    client.chat.completions.create.return_value = reply(content=json.dumps(partial))
    result = run_triage(ALERT, client=client, model="test")
    assert result.analysis is None and result.requires_human_review
    assert result.review_reasons == ["invalid_analysis"]
    assert result.failure.validation.model_dump() == {
        "count": 2,
        "fields": ["reasoning_summary", "recommended_actions"],
        "types": ["missing"],
    }
    assert "CPU high" not in result.model_dump_json()


@pytest.mark.parametrize(
    "answer,fields,types",
    [
        (reply(content="{private"), [], ["json_invalid"]),
        (confident(likely_cause="unknown"), ["likely_cause"], ["value_error"]),
        (confident(reasoning_summary="Insufficient evidence."),
         ["reasoning_summary"], ["value_error"]),
        (confident(recommended_actions=[]), ["recommended_actions"], ["too_short"]),
    ],
)
def test_invalid_abstentions_still_fail_closed(client, answer, fields, types):
    client.chat.completions.create.return_value = answer
    result = run_triage(ALERT, client=client, model="test")
    assert result.analysis is None and result.requires_human_review
    assert result.error == "invalid_analysis"
    assert result.failure.validation.model_dump() == {
        "count": 1, "fields": fields, "types": types,
    }


@pytest.mark.parametrize(
    "names",
    [
        ["get_recent_logs"],
        ["check_service_health"],
        ["check_service_health", "get_recent_logs"],
        ["get_deployment_history"],
        ["get_deployment_history", "get_recent_logs", "check_service_health"],
    ],
)
def test_cpu_fixture_never_accepts_future_database_evidence(client, names):
    path = Path("data/incidents/incident_001_cpu_spike.json")
    alert = Alert.model_validate_json(path.read_bytes())
    create = client.chat.completions.create
    create.side_effect = [
        reply(*(tool(str(i), name) for i, name in enumerate(names))),
        confident(evidence=["Logs show database connection timeouts"]),
        confident(evidence=["Logs show database connection timeouts"]),
    ]
    result = run_triage(alert, client=client, model="test")
    assert result.requires_human_review
    assert "insufficient_evidence" in result.review_reasons
    assert result.tool_calls == len(names) and not result.tool_errors
    assert result.model_requests == 3
    for message in create.call_args.kwargs["messages"]:
        if message["role"] == "tool":
            assert "2026-12-23" not in message["content"]
            assert "Database connection" not in message["content"]


def test_successful_empty_diagnostics_do_not_support_a_diagnosis(client):
    path = Path("data/incidents/incident_002_deployment_failed.json")
    alert = Alert.model_validate_json(path.read_bytes())
    args = json.dumps({"service_name": "payment-api", "environment": "staging"})
    create = client.chat.completions.create
    create.side_effect = [
        reply(
            tool("a", "get_recent_logs", args),
            tool("b", "get_deployment_history", args),
            tool("c", "check_service_health", args),
        ),
        confident(),
        confident(),
    ]
    result = run_triage(alert, client=client, model="test")
    assert result.tool_calls == 3 and not result.tool_errors
    assert all(attempt.status == "succeeded" for attempt in result.tool_history)
    assert result.requires_human_review
    assert "insufficient_evidence" in result.review_reasons
    assert "unavailable_diagnostics" in result.review_reasons


def test_partial_coverage_escalates_even_with_other_useful_data(client, monkeypatch):
    monkeypatch.setattr("app.tools.diagnostics.MOCK_LOGS", [])
    client.chat.completions.create.side_effect = [
        reply(tool("a"), tool("b", "get_recent_logs")),
        confident(),
        confident(),
    ]
    result = run_triage(ALERT, client=client, model="test")
    assert result.requires_human_review
    assert "unavailable_diagnostics" in result.review_reasons


def test_claim_about_unqueried_source_requires_review(client):
    baseline_cause = classify_alert(ALERT).likely_cause
    client.chat.completions.create.side_effect = [
        reply(tool("a")),
        confident(
            likely_cause=baseline_cause,
            evidence=["Logs confirm the alert's diagnosis category"],
        ),
        confident(
            likely_cause=baseline_cause,
            evidence=["Logs confirm the alert's diagnosis category"],
        ),
    ]
    result = run_triage(ALERT, client=client, model="test")
    assert result.review_reasons == ["unavailable_diagnostics"]


def test_claimed_evidence_alone_is_insufficient(client):
    client.chat.completions.create.return_value = confident()
    result = run_triage(ALERT, client=client, model="test")
    assert result.requires_human_review
    assert "insufficient_evidence" in result.review_reasons


def test_scope_failure_survives_confident_response(client):
    wrong = json.dumps({"service_name": "other", "environment": "production"})
    client.chat.completions.create.side_effect = [
        reply(tool("a", arguments=wrong), tool("b")),
        confident(),
        confident(),
    ]
    result = run_triage(ALERT, client=client, model="test")
    assert result.tool_errors == ["scope_mismatch"]
    assert result.requires_human_review
    assert "diagnostic_failure" in result.review_reasons


@pytest.mark.parametrize(
    "failure,code",
    [
        (APITimeoutError(REQUEST), "model_timeout"),
        (GroqError("private"), "model_request_failed"),
        (reply(tool("a")), "incomplete_response"),
        (reply(content="{"), "invalid_analysis"),
    ],
)
def test_unusable_analysis_escalates(client, failure, code):
    client.chat.completions.create.side_effect = [failure]
    result = run_triage(ALERT, client=client, model="test", max_tool_calls=0)
    assert result.analysis is None
    assert result.requires_human_review
    assert result.review_reasons == [code]
    assert result.error == code
    assert "private" not in result.model_dump_json()


def test_sdk_mock_transport_verifies_real_request_shape():
    requests = []

    def respond(request):
        payload = json.loads(request.content)
        requests.append(payload)
        assert request.extensions["timeout"]["read"] == 30.0
        if len(requests) == 1:
            assert payload["tools"] == TOOL_DEFINITIONS
            assert "response_format" not in payload
            choice = reply(tool("health")).choices[0]
        else:
            assert "tools" not in payload and "tool_choice" not in payload
            assert payload["response_format"]["json_schema"]["strict"] is True
            assert payload["messages"][-2]["tool_call_id"] == "health"
            choice = confident().choices[0]
        return httpx.Response(
            200,
            json={
                "id": "mock",
                "created": 1,
                "model": "test",
                "object": "chat.completion",
                "choices": [choice.model_dump()],
            },
        )

    with Groq(
        api_key="mock",
        base_url="https://example.invalid",
        http_client=httpx.Client(transport=httpx.MockTransport(respond)),
    ) as sdk:
        result = run_triage(ALERT, client=sdk, model="test", max_tool_calls=1)
    assert len(requests) == 2
    assert result.analysis is not None
    assert result.review_reasons == ["tool_budget_exhausted"]


def test_sdk_does_not_retry_rate_limit():
    respond = Mock(return_value=httpx.Response(429, json={"error": "private"}))
    with Groq(
        api_key="mock",
        base_url="https://example.invalid",
        http_client=httpx.Client(transport=httpx.MockTransport(respond)),
    ) as sdk:
        result = run_triage(ALERT, client=sdk, model="test")
    respond.assert_called_once()
    assert result.review_reasons == ["rate_limited"]


def test_source_outage_forces_review(client, monkeypatch):
    monkeypatch.setattr("app.tools.diagnostics.MOCK_HEALTH", None)
    client.chat.completions.create.side_effect = [
        reply(tool("a")),
        confident(),
        confident(),
    ]
    result = run_triage(ALERT, client=client, model="test")
    assert result.requires_human_review
    assert result.tool_errors == ["diagnostic_source_unavailable"]
    assert "diagnostic_failure" in result.review_reasons


def test_third_request_http_failure_and_partial_usage():
    model = "openai/gpt-oss-20b"
    names = ["get_recent_logs", "check_service_health"]
    requests = []

    def respond(request):
        payload = json.loads(request.content)
        messages = payload["messages"]
        index = len(requests)
        requests.append(index)
        assert "response_format" not in payload
        assert payload["tool_choice"] == "auto"
        assert [m["role"] for m in messages] == [
            "system",
            "user",
            *(["assistant", "tool"] * index),
        ]
        for i in range(index):
            assistant, result = messages[2 + i * 2 : 4 + i * 2]
            assert "reasoning" not in assistant
            assert assistant["tool_calls"][0]["id"] == result["tool_call_id"] == str(i)
            assert isinstance(json.loads(result["content"]), (dict, list))
        if index == 2:
            return httpx.Response(
                400,
                json={
                    "error": {
                        "code": "tool_use_failed",
                        "message": "private body",
                        "failed_generation": "private output",
                    }
                },
            )
        choice = reply(tool(str(index), names[index])).choices[0].model_dump()
        choice["message"]["reasoning"] = "private reasoning"
        return httpx.Response(
            200,
            json={
                "id": "mock",
                "object": "chat.completion",
                "created": 1,
                "model": model,
                "choices": [choice],
                "usage": {
                    "prompt_tokens": 100,
                    "completion_tokens": 10,
                    "total_tokens": 110,
                },
            },
        )

    with Groq(
        api_key="private",
        base_url="https://example.invalid",
        http_client=httpx.Client(transport=httpx.MockTransport(respond)),
    ) as sdk:
        result = run_triage(ALERT, client=sdk, model=model)
    assert result.configured_model == model
    assert result.model_requests == len(requests) == 3
    assert result.tool_calls == 2
    assert [attempt.name for attempt in result.tool_history] == names
    assert [attempt.request_number for attempt in result.tool_history] == [1, 2]
    assert all(t.status == "succeeded" for t in result.tool_history)
    assert result.error == "model_request_failed"
    assert result.requires_human_review and result.review_reasons == [result.error]
    assert result.failure.model_dump() == {
        "stage": "provider_http",
        "request_number": 3,
        "http_status": 400,
        "exception_class": "BadRequestError",
        "provider_code": "tool_use_failed",
        "validation": None,
    }
    assert result.token_usage.model_dump() == {
        "status": "partial",
        "prompt_tokens": 200,
        "completion_tokens": 20,
        "total_tokens": 220,
    }
    for forbidden in (
        "private",
        "authorization",
        "payment-api",
        "failed_generation",
        "Database connection timed out",
        "arguments",
        "reasoning",
    ):
        assert forbidden not in result.model_dump_json()


@pytest.mark.parametrize("code", ["private", "tool_use_failed private", {"private": 1}])
def test_unsafe_provider_codes_are_omitted(client, code):
    client.chat.completions.create.side_effect = BadRequestError(
        "private", response=httpx.Response(400, request=REQUEST), body={"code": code}
    )
    result = run_triage(ALERT, client=client, model="private")
    assert result.failure.provider_code is None
    assert result.configured_model is None
    assert "private" not in result.model_dump_json()
    assert result.token_usage.status == "unavailable"
    assert result.token_usage.total_tokens is None


@pytest.mark.parametrize(
    "exc,stage,status",
    [
        (ValueError("private"), "local_request", None),
        (json.JSONDecodeError("private", "private", 0), "response_parsing", None),
        (
            APIResponseValidationError(
                httpx.Response(200, request=REQUEST), {"private": True}
            ),
            "response_parsing",
            200,
        ),
    ],
)
def test_local_and_sdk_failures(client, exc, stage, status):
    client.chat.completions.create.side_effect = exc
    result = run_triage(ALERT, client=client, model="test")
    assert result.failure.stage == stage
    assert result.failure.exception_class == type(exc).__name__
    assert result.failure.http_status == status
    assert result.failure.request_number == 1
    assert result.error == "model_request_failed"
    assert result.requires_human_review
    assert "private" not in result.model_dump_json()


def test_tool_failures_and_unknown_names_are_safe(client, monkeypatch):
    monkeypatch.setattr("app.tools.diagnostics.MOCK_HEALTH", None)
    client.chat.completions.create.side_effect = [
        reply(tool("a"), tool("b", "private"), tool("c", "get_recent_logs", "private")),
        reply(content="private"),
        reply(content="private"),
    ]
    result = run_triage(ALERT, client=client, model="test")
    assert [(t.name, t.status) for t in result.tool_history] == [
        ("check_service_health", "failed"),
        (None, "rejected"),
        ("get_recent_logs", "rejected"),
    ]
    assert result.failure.stage == "analysis_validation"
    assert result.review_reasons == ["invalid_analysis", "diagnostic_failure"]
    assert "private" not in result.model_dump_json()


@pytest.mark.parametrize("missing", [True, False])
def test_success_usage_coverage(client, missing):
    first, middle, last = reply(tool("a")), confident(), confident()
    middle.usage = SimpleNamespace(prompt_tokens=4, completion_tokens=1, total_tokens=5)
    last.usage = SimpleNamespace(prompt_tokens=10, completion_tokens=5, total_tokens=15)
    if not missing:
        first.usage = SimpleNamespace(
            prompt_tokens=8, completion_tokens=2, total_tokens=10
        )
    client.chat.completions.create.side_effect = [first, middle, last]
    result = run_triage(ALERT, client=client, model="test")
    assert result.failure is None
    assert result.token_usage.status == ("partial" if missing else "complete")
    assert result.token_usage.total_tokens == (20 if missing else 30)
    assert result.model_requests == 3
    assert not result.requires_human_review
