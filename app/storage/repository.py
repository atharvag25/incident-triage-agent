from typing import Protocol
from uuid import UUID

from app.schemas.agent import TriageOutcome
from app.schemas.alert import Alert
from app.schemas.incident_record import IncidentRecord


class IncidentRepository(Protocol):
    """Storage contract implemented by local and future cloud repositories."""

    def save(self, alert: Alert, outcome: TriageOutcome) -> IncidentRecord: ...

    def get(self, incident_id: UUID) -> IncidentRecord | None: ...

    def delete(self, incident_id: UUID) -> bool: ...
