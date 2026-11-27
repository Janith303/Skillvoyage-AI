"""Domain entities and value objects shared by every layer."""

from dataclasses import dataclass, field
from datetime import date, datetime
from enum import IntEnum, StrEnum
from typing import Literal


class TargetLanguage(StrEnum):
    """Languages a worker learns to speak with tourists."""

    GERMAN = "de"
    RUSSIAN = "ru"
    CHINESE = "zh"


class SupportLanguage(StrEnum):
    """Languages used to explain things to the worker."""

    SINHALA = "si"
    TAMIL = "ta"
    ENGLISH = "en"


class JobType(StrEnum):
    """What the worker does for a living (honest role labels, per the proposal)."""

    DRIVER = "driver"
    VENDOR = "vendor"
    HOST = "host"
    RESTAURANT = "restaurant"
    GUIDE = "guide"
    OTHER = "other"


class SpeakingLevel(IntEnum):
    """Speaking levels from the proposal (Table 9)."""

    WELCOME = 1
    HELPER = 2
    GUIDE = 3


@dataclass(frozen=True, slots=True)
class Worker:
    """A local tourism worker."""

    id: int
    name: str
    job: JobType
    town: str
    support_language: SupportLanguage
    strengths: tuple[str, ...] = ()
    strengths_confirmed: bool = False
    """Strengths stay 'self-described' until tourist reviews confirm them."""
    job_description: str | None = None


@dataclass(frozen=True, slots=True)
class LanguageProgress:
    """A worker's progress in one target language."""

    worker_id: int
    language: TargetLanguage
    placement_level: SpeakingLevel | None = None
    verified_level: SpeakingLevel | None = None
    quests_completed: int = 0


@dataclass(frozen=True, slots=True)
class Badge:
    """Exam-earned or explicitly administrator-approved language verification."""

    id: int
    worker_id: int
    language: TargetLanguage
    level: SpeakingLevel
    score: float | None
    issued_on: date
    expires_on: date
    source: Literal["exam", "admin"] = "exam"
    revoked: bool = False

    def is_active(self, on: date) -> bool:
        """Return True if the badge has not expired on the given date."""
        return not self.revoked and self.issued_on <= on <= self.expires_on


@dataclass(frozen=True, slots=True)
class Review:
    """A tourist review of a completed booking."""

    id: int
    worker_id: int
    rating: int
    comment: str
    created_on: date


@dataclass(frozen=True, slots=True)
class NextStep:
    """The Coach Planner's decision about what a worker does next."""

    worker_id: int
    language: TargetLanguage
    level: SpeakingLevel
    quest: str
    reason: str
    created_on: date


@dataclass(frozen=True, slots=True)
class AgentEvent:
    """One recorded step of an agent run (the audit trail)."""

    run_id: str
    agent: str
    kind: str
    payload: str
    created_at: datetime


@dataclass(frozen=True, slots=True)
class Scenario:
    """A role-play situation the AI tourist plays."""

    id: str
    job: JobType
    level: SpeakingLevel
    language: TargetLanguage
    situation: str
    tourist_opening: str


@dataclass(frozen=True, slots=True)
class ExamResult:
    """Outcome of grading one spoken exam."""

    worker_id: int
    language: TargetLanguage
    level: SpeakingLevel
    score: float
    passed: bool
    breakdown: dict[str, float] = field(default_factory=dict)
    badge: Badge | None = None


@dataclass(frozen=True, slots=True)
class RankedWorker:
    """A verified worker with an explainable ranking score."""

    worker: Worker
    language: TargetLanguage
    verified_level: SpeakingLevel
    score: float
    breakdown: dict[str, float] = field(default_factory=dict)
