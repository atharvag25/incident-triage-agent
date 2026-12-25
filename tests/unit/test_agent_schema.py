import pytest
from pydantic import ValidationError

from app.schemas.agent import AgentAnalysis


@pytest.fixture
def valid_analysis():
    return {
        "likely_cause": "CPU resource saturation",
        "confidence": "high",
        "evidence": ["CPU utilization reached 95%"],
        "recommended_actions": ["Inspect CPU usage trends"],
        "reasoning_summary": "CPU utilization exceeded the threshold.",
    }


def test_valid_agent_analysis(valid_analysis):
    result = AgentAnalysis.model_validate(valid_analysis)

    assert result.confidence == "high"
    assert result.likely_cause == "CPU resource saturation"


def test_unknown_cause_allowed(valid_analysis):
    valid_analysis["likely_cause"] = None
    valid_analysis["confidence"] = "low"

    result = AgentAnalysis.model_validate(valid_analysis)

    assert result.likely_cause is None
    assert result.confidence == "low"


def test_invalid_confidence_rejected(valid_analysis):
    valid_analysis["confidence"] = "extremely_high"

    with pytest.raises(ValidationError):
        AgentAnalysis.model_validate(valid_analysis)


def test_missing_required_field_rejected(valid_analysis):
    del valid_analysis["evidence"]

    with pytest.raises(ValidationError):
        AgentAnalysis.model_validate(valid_analysis)


def test_extra_field_rejected(valid_analysis):
    valid_analysis["approved"] = True

    with pytest.raises(ValidationError):
        AgentAnalysis.model_validate(valid_analysis)


def test_empty_reasoning_rejected(valid_analysis):
    valid_analysis["reasoning_summary"] = ""

    with pytest.raises(ValidationError):
        AgentAnalysis.model_validate(valid_analysis)