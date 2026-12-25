"""SQLite implementation of the incident repository contract."""

import sqlite3
from contextlib import closing
from datetime import datetime, timezone
from pathlib import Path
from uuid import UUID

from app.schemas.agent import TriageOutcome
from app.schemas.alert import Alert
from app.schemas.incident_record import IncidentRecord


class SQLiteIncidentRepository:
    def __init__(self, database_path: Path) -> None:
        self.database_path = Path(database_path)
        self.database_path.parent.mkdir(parents=True, exist_ok=True)
        with closing(sqlite3.connect(self.database_path)) as connection:
            with connection:
                connection.execute(
                    """
                    CREATE TABLE IF NOT EXISTS incidents (
                        incident_id TEXT PRIMARY KEY,
                        observed_at TEXT NOT NULL,
                        saved_at TEXT NOT NULL,
                        requires_human_review INTEGER NOT NULL
                            CHECK (requires_human_review IN (0, 1)),
                        alert_json TEXT NOT NULL,
                        outcome_json TEXT NOT NULL
                    )
                    """
                )

    def save(self, alert: Alert, outcome: TriageOutcome) -> IncidentRecord:
        record = IncidentRecord(
            alert=alert,
            outcome=outcome,
            saved_at=datetime.now(timezone.utc),
        )
        with closing(sqlite3.connect(self.database_path)) as connection:
            with connection:
                connection.execute(
                    """
                    INSERT INTO incidents (
                        incident_id, observed_at, saved_at,
                        requires_human_review, alert_json, outcome_json
                    ) VALUES (?, ?, ?, ?, ?, ?)
                    """,
                    (
                        str(alert.alert_id),
                        alert.observed_at.isoformat(),
                        record.saved_at.isoformat(),
                        int(outcome.requires_human_review),
                        alert.model_dump_json(),
                        outcome.model_dump_json(),
                    ),
                )
        return record

    def get(self, incident_id: UUID) -> IncidentRecord | None:
        with closing(sqlite3.connect(self.database_path)) as connection:
            row = connection.execute(
                """
                SELECT observed_at, saved_at, requires_human_review,
                       alert_json, outcome_json
                FROM incidents WHERE incident_id = ?
                """,
                (str(incident_id),),
            ).fetchone()
        if row is None:
            return None

        alert = Alert.model_validate_json(row[3])
        outcome = TriageOutcome.model_validate_json(row[4])
        status_mismatch = bool(row[2]) != outcome.requires_human_review
        time_mismatch = datetime.fromisoformat(row[0]) != alert.observed_at
        if alert.alert_id != incident_id or status_mismatch or time_mismatch:
            raise ValueError(
                "Stored incident identity, time or review status is inconsistent"
            )
        return IncidentRecord(
            alert=alert,
            outcome=outcome,
            saved_at=datetime.fromisoformat(row[1]),
        )

    def delete(self, incident_id: UUID) -> bool:
        with closing(sqlite3.connect(self.database_path)) as connection:
            with connection:
                cursor = connection.execute(
                    "DELETE FROM incidents WHERE incident_id = ?",
                    (str(incident_id),),
                )
        return cursor.rowcount == 1
