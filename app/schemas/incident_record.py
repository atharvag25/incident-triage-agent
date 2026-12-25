from datetime import datetime, timedelta

from pydantic import BaseModel, ConfigDict, field_validator

from app.schemas.agent import TriageOutcome
from app.schemas.alert import Alert


class IncidentRecord(BaseModel):
    model_config = ConfigDict(extra="forbid")

    alert: Alert
    outcome: TriageOutcome
    saved_at: datetime

    @field_validator("saved_at")
    @classmethod
    def validate_saved_at_utc(cls, value: datetime) -> datetime:
        if value.tzinfo is None or value.utcoffset() != timedelta(0):
            raise ValueError("saved_at must be a UTC timestamp")
        return value
