"""Run a single validated synthetic alert with an explicitly enabled live client."""

import argparse
import json
import os
import sqlite3
import sys
from pathlib import Path

from dotenv import load_dotenv
from groq import Groq, GroqError

from app.agent.triage_agent import run_triage
from app.schemas.alert import Alert
from app.storage.repository import IncidentRepository
from app.storage.sqlite_repository import SQLiteIncidentRepository


def configured_client() -> tuple[Groq, str]:
    load_dotenv(Path(".env"), override=False)
    key = os.getenv("GROQ_API_KEY", "").strip()
    model = os.getenv("GROQ_MODEL", "openai/gpt-oss-20b").strip()
    if not key or not model:
        raise ValueError("Missing configuration")
    return Groq(api_key=key, max_retries=0), model


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("incident", type=Path)
    parser.add_argument(
        "--live",
        action="store_true",
        required=True,
        help="Send this alert and diagnostic results to Groq",
    )
    parser.add_argument(
        "--database",
        type=Path,
        help="Optionally save the validated alert and triage outcome to SQLite",
    )
    args = parser.parse_args(argv)
    try:
        alert = Alert.model_validate_json(args.incident.read_bytes())
    except (ValueError, OSError):
        print("Cannot read a valid Alert JSON file.", file=sys.stderr)
        return 2
    try:
        client, model = configured_client()
    except (OSError, ValueError, GroqError):
        print("Check GROQ_API_KEY and GROQ_MODEL configuration.", file=sys.stderr)
        return 2
    with client:
        outcome = run_triage(alert, client=client, model=model)
    if args.database is not None:
        try:
            repository: IncidentRepository = SQLiteIncidentRepository(args.database)
            repository.save(alert, outcome)
        except (OSError, sqlite3.Error):
            print("Incident outcome persistence failed.", file=sys.stderr)
            return 1
    # Escape Unicode for legacy Windows stdout encodings without losing text.
    print(json.dumps(outcome.model_dump(mode="json"), ensure_ascii=True, indent=2))
    return 1 if outcome.error else 0


if __name__ == "__main__":
    raise SystemExit(main())
