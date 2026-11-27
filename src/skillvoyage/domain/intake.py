"""Data for prompt-led worker discovery and provisional placement."""

from collections.abc import Sequence
from dataclasses import dataclass, field
from typing import Literal, Protocol

from skillvoyage.domain.models import JobType, SpeakingLevel, TargetLanguage


@dataclass(slots=True)
class IntakeProfile:
    """Only facts supplied by the worker; these are not verified credentials."""

    goal: str = ""
    job: JobType | None = None
    custom_job: str = ""
    language: TargetLanguage | None = None
    experience: str = ""
    areas: tuple[str, ...] = ()
    local_knowledge: str = ""
    knowledge: Literal["none", "some", "comfortable"] | None = None
    knowledge_note: str = ""


@dataclass(slots=True)
class IntakeMessage:
    """One line in the discovery conversation."""

    role: Literal["user", "assistant"]
    text: str


@dataclass(frozen=True, slots=True)
class PlacementAdvice:
    """A suggested learning level, never a badge or verified qualification."""

    level: SpeakingLevel
    confidence: float
    evidence: str


@dataclass(slots=True)
class IntakeConversation:
    """Persisted discovery state, including enough context to resume on refresh."""

    id: str
    profile: IntakeProfile = field(default_factory=IntakeProfile)
    messages: list[IntakeMessage] = field(default_factory=list)
    stage: Literal["discovery", "placement", "ready"] = "discovery"
    awaiting: str = ""
    placement_answers: list[str] = field(default_factory=list)
    placement: PlacementAdvice | None = None
    worker_id: int | None = None
    revision: int = 0
    coach_messages: list[IntakeMessage] = field(default_factory=list)
    reply_language: Literal["en", "si"] = "en"


class ProfileInterpreter(Protocol):
    """Language understanding injected into the discovery service."""

    def extract(
        self, profile: IntakeProfile, messages: Sequence[IntakeMessage], awaiting: str
    ) -> IntakeProfile:
        """Extract explicit worker facts, preserving unknown values."""
        ...

    def assess(self, conversation: IntakeConversation) -> PlacementAdvice:
        """Judge demonstrated text ability and recommend a conservative starting level."""
        ...
