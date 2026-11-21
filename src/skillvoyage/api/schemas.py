"""Request bodies for the HTTP API. Pydantic checks shapes; the platform checks the rules."""

from typing import Literal

from pydantic import BaseModel, Field

LanguageCode = Literal["de", "ru", "zh"]
SessionKindName = Literal["interview", "placement", "quest", "exam"]


class StartSessionBody(BaseModel):
    """Open an interview, placement check, quest or exam."""

    kind: SessionKindName
    worker_id: int
    language: LanguageCode | None = None
    level: Literal[1, 2, 3] | None = None


class AnswerBody(BaseModel):
    """The worker's answer, with how long it took (exams use the time limit)."""

    text: str = Field(default="", max_length=2000)
    elapsed_seconds: float | None = Field(default=None, ge=0, le=3600)


class ReviewBody(BaseModel):
    """A tourist's review of a worker."""

    worker_id: int
    language: LanguageCode
    rating: int = Field(ge=1, le=5)
    comment: str = Field(default="", max_length=500)
