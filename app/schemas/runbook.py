from pydantic import BaseModel, ConfigDict, Field


class RunbookDocument(BaseModel):
    model_config = ConfigDict(extra="forbid")

    source_id: str = Field(pattern=r"^[a-z0-9]+(?:-[a-z0-9]+)*$")
    title: str = Field(min_length=1)
    content: str = Field(min_length=20)
    recommendations: list[str] = Field(min_length=1)


class RetrievedRunbook(RunbookDocument):
    score: float = Field(gt=0, le=1)


class RunbookReference(BaseModel):
    model_config = ConfigDict(extra="forbid")

    source_id: str
    title: str
