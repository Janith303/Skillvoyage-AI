"""Types for the learning loop: sessions, turns, assessments, quests and roadmaps."""

from dataclasses import dataclass, field
from datetime import date
from enum import StrEnum
from typing import Any

from skillvoyage.domain.models import JobType, SpeakingLevel, TargetLanguage


class SessionKind(StrEnum):
    """What a conversation between a worker and an agent is for."""

    INTERVIEW = "interview"
    PLACEMENT = "placement"
    QUEST = "quest"
    EXAM = "exam"


class SessionStatus(StrEnum):
    """Lifecycle of a session."""

    ACTIVE = "active"
    ENDED = "ended"
    """The conversation is over; the outcome is not recorded yet (for example an exam grade)."""
    FINALIZED = "finalized"


class Speaker(StrEnum):
    """Who said a line."""

    AGENT = "agent"
    WORKER = "worker"


class RoadmapStatus(StrEnum):
    """State of one roadmap entry."""

    PENDING = "pending"
    DONE = "done"
    SKIPPED = "skipped"


@dataclass(frozen=True, slots=True)
class Mistake:
    """One mistake and how to fix it, explained in the worker's own language."""

    wrong: str
    correct: str
    explanation: str
    pronunciation: str = ""
    """The correct phrase written in the worker's script (Sinhala or Tamil letters)."""


@dataclass(frozen=True, slots=True)
class TurnAssessment:
    """The Speech Coach's judgement of one worker answer (each rating 0.0 to 1.0)."""

    understandable: float
    correct: float
    polite: float
    feedback: str = ""
    mistakes: tuple[Mistake, ...] = ()
    weak_areas: tuple[str, ...] = ()

    @property
    def average(self) -> float:
        """Mean of the three ratings."""
        return (self.understandable + self.correct + self.polite) / 3


@dataclass(frozen=True, slots=True)
class Turn:
    """One line in a session."""

    index: int
    speaker: Speaker
    text: str
    assessment: TurnAssessment | None = None
    timed_out: bool = False
    elapsed_seconds: float | None = None
    english_meaning: str | None = None
    sinhala_meaning: str | None = None
    pronunciation: str | None = None


@dataclass(frozen=True, slots=True)
class Session:
    """A conversation between a worker and an agent."""

    id: int
    worker_id: int
    kind: SessionKind
    difficulty: int
    status: SessionStatus
    max_turns: int
    started_on: date
    language: TargetLanguage | None = None
    level: SpeakingLevel | None = None
    scenario_id: str | None = None
    quest_id: str | None = None
    roadmap_item_id: int | None = None
    outcome: dict[str, Any] = field(default_factory=dict)


@dataclass(frozen=True, slots=True)
class Quest:
    """A practice quest from the catalogue."""

    id: str
    title: str
    level: SpeakingLevel
    brief: str
    """What the AI tourist should make the worker practise."""
    skills: tuple[str, ...]
    jobs: tuple[JobType, ...] = ()
    """Jobs this quest suits; empty means every job."""


@dataclass(frozen=True, slots=True)
class RoadmapItem:
    """One step on a worker's personal roadmap."""

    id: int
    worker_id: int
    language: TargetLanguage
    level: SpeakingLevel
    quest_id: str
    position: int
    status: RoadmapStatus
    reason: str
    added_by: str
    attempts: int = 0
