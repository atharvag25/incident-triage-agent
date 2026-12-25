import json
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import MagicMock

import pytest
from groq.types.chat.chat_completion import Choice

from app.agent import cli
from app.schemas.alert import Alert
from app.storage.sqlite_repository import SQLiteIncidentRepository

INCIDENT = "data/incidents/incident_001_cpu_spike.json"


@pytest.fixture
def client(monkeypatch):
    monkeypatch.setattr(cli, "load_dotenv", lambda *a, **kw: None)
    monkeypatch.setenv("GROQ_API_KEY", "mock-only-token")
    monkeypatch.delenv("GROQ_MODEL", raising=False)
    client = MagicMock()
    client.with_options.return_value = client
    monkeypatch.setattr(cli, "Groq", MagicMock(return_value=client))
    return client


@pytest.mark.parametrize("summary", ["No logs", "No time\u2011aligned observations."])
def test_cli_validated_json(client, capsys, summary):
    answer = {
        "likely_cause": None,
        "confidence": "low",
        "evidence": [],
        "recommended_actions": ["Inspect logs"],
        "reasoning_summary": summary,
    }
    choice = Choice.model_validate(
        {
            "index": 0,
            "finish_reason": "stop",
            "message": {"role": "assistant", "content": json.dumps(answer)},
        }
    )
    client.chat.completions.create.return_value = SimpleNamespace(choices=[choice])
    assert cli.main([INCIDENT, "--live"]) == 0
    output = capsys.readouterr()
    assert "mock-only-token" not in output.out + output.err
    assert json.loads(output.out.encode("cp1252"))["analysis"] == answer
    assert json.loads(output.out)["requires_human_review"]
    assert (
        client.chat.completions.create.call_args.kwargs["model"] == "openai/gpt-oss-20b"
    )


def test_cli_requires_config(client, monkeypatch, capsys):
    monkeypatch.delenv("GROQ_API_KEY")
    assert cli.main([INCIDENT, "--live"]) == 2
    assert "GROQ_API_KEY" in capsys.readouterr().err
    cli.Groq.assert_not_called()


def test_cli_rejects_invalid_input_before_config(client, tmp_path, capsys):
    path = tmp_path / "alert.json"
    assert cli.main([str(path), "--live"]) == 2
    path.write_text('{"private": true}', encoding="utf-8")
    assert cli.main([str(path), "--live"]) == 2
    assert "private" not in capsys.readouterr().err
    cli.Groq.assert_not_called()


def test_cli_requires_opt_in(client):
    with pytest.raises(SystemExit) as exc:
        cli.main([INCIDENT])
    assert exc.value.code == 2
    cli.Groq.assert_not_called()


def test_cli_safe_timeout(client, capsys):
    client.chat.completions.create.side_effect = TimeoutError("private")
    assert cli.main([INCIDENT, "--live"]) == 1
    output = capsys.readouterr()
    assert "private" not in output.out + output.err
    assert json.loads(output.out)["error"] == "model_timeout"


def test_cli_saves_validated_incident_and_outcome_to_temporary_database(
    client, capsys, tmp_path
):
    answer = {
        "likely_cause": None,
        "confidence": "low",
        "evidence": [],
        "recommended_actions": ["Inspect process metrics"],
        "reasoning_summary": "No diagnostic records establish a cause.",
    }
    choice = Choice.model_validate(
        {
            "index": 0,
            "finish_reason": "stop",
            "message": {"role": "assistant", "content": json.dumps(answer)},
        }
    )
    client.chat.completions.create.return_value = SimpleNamespace(choices=[choice])
    database = tmp_path / "incidents.sqlite3"

    assert cli.main([INCIDENT, "--live", "--database", str(database)]) == 0

    alert = Alert.model_validate_json(Path(INCIDENT).read_bytes())
    record = SQLiteIncidentRepository(database).get(alert.alert_id)
    assert record is not None
    assert record.alert == alert
    assert record.outcome.analysis is not None
    assert record.outcome.analysis.model_dump() == answer
    assert record.outcome.requires_human_review
    assert json.loads(capsys.readouterr().out)["runbook_sources"]
