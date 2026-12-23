from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field

from app.schemas.alert import Severity


class TriageResult(BaseModel):
    model_config = ConfigDict(extra="forbid")

    alert_id: UUID
    assessed_severity: Severity
    severity_basis: str
    likely_cause: str = Field(min_length=1)
    evidence: list[str]
    recommended_actions: list[str]
    requires_human_review: bool = True
