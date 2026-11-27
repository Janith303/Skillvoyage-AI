"""A selectable learning path with level assessments and honest practice-mode progress."""

from collections.abc import Callable
from dataclasses import asdict
from datetime import date
from typing import Any

from skillvoyage.domain.learning import RoadmapItem, RoadmapStatus, SessionKind
from skillvoyage.domain.models import SpeakingLevel, TargetLanguage
from skillvoyage.errors import ValidationError
from skillvoyage.services.catalogue import QuestCatalogue
from skillvoyage.services.sessions import SessionService
from skillvoyage.storage.repositories import Repositories

_TITLES = {1: "Welcome", 2: "Everyday helper", 3: "Confident communicator"}
_GOALS = {
    1: "Start conversations, welcome customers, and handle simple prices.",
    2: "Give clear directions, explain your service, and solve everyday requests.",
    3: "Share local stories, handle complaints, and respond to unexpected situations.",
}


def _progress_counts(items: list[RoadmapItem]) -> tuple[int, int]:
    """Count active roadmap progress without letting optional practice expand its denominator."""
    required = [
        item
        for item in items
        if item.status is not RoadmapStatus.SKIPPED and item.added_by != "learning_coach"
    ]
    optional_completed = sum(
        item.status is RoadmapStatus.DONE for item in items if item.added_by == "learning_coach"
    )
    completed = sum(item.status is RoadmapStatus.DONE for item in required)
    return min(completed + optional_completed, len(required)), len(required)


class JourneyService:
    """Derive available quests and exam gates from the existing persisted learning rules."""

    def __init__(
        self,
        repos: Repositories,
        sessions: SessionService,
        catalogue: QuestCatalogue,
        clock: Callable[[], date],
        *,
        practice: bool,
    ) -> None:
        self._repos, self._sessions, self._catalogue = repos, sessions, catalogue
        self._clock, self.practice = clock, practice

    def _passed(self, worker_id: int, language: TargetLanguage, level: SpeakingLevel) -> bool:
        held = self._repos.badges.highest_active_level(worker_id, language, self._clock())
        if held is not None and held >= level:
            return True
        exam = self._repos.sessions.latest_exam(worker_id, language, level)
        return bool(
            self.practice and exam and exam.outcome.get("practice") and exam.outcome.get("passed")
        )

    def _unlock_reason(
        self, worker_id: int, language: TargetLanguage, level: SpeakingLevel
    ) -> str | None:
        levels = sorted({item.level for item in self._repos.roadmap.list(worker_id, language)})
        for previous in levels:
            if previous < level and not self._passed(worker_id, language, previous):
                return f"Pass the Level {int(previous)} assessment to unlock this level."
        return None

    def require_quest(
        self, worker_id: int, language: TargetLanguage, item_id: int | None
    ) -> RoadmapItem:
        """Validate ownership, pending state, and level gates before a selected quest starts."""
        items = self._repos.roadmap.list(worker_id, language)
        item = (
            next((item for item in items if item.id == item_id), None)
            if item_id
            else next(
                (item for item in items if item.status is RoadmapStatus.PENDING),
                None,
            )
        )
        if item is None or item.status is not RoadmapStatus.PENDING:
            msg = "Choose an available quest from your roadmap."
            raise ValidationError(msg)
        reason = self._unlock_reason(worker_id, language, item.level)
        if reason:
            raise ValidationError(reason)
        return item

    def require_exam(self, worker_id: int, language: TargetLanguage, level: SpeakingLevel) -> None:
        """Enforce previous level assessments as well as the session engine's exam rules."""
        reason = self._unlock_reason(worker_id, language, level)
        if reason:
            raise ValidationError(reason)
        if self._passed(worker_id, language, level):
            msg = "You have already passed this level's assessment."
            raise ValidationError(msg)

    def snapshot(self, worker_id: int, language: TargetLanguage) -> dict[str, Any]:
        """Describe every selectable quest, assessment, and career milestone for the screen."""
        items = self._repos.roadmap.list(worker_id, language)
        active = self._repos.sessions.open_for_worker(worker_id, language)
        credential = self._repos.badges.highest_active_badge(worker_id, language, self._clock())
        levels: list[dict[str, Any]] = []
        for level in sorted({item.level for item in items}):
            scoped = [item for item in items if item.level == level]
            reason = self._unlock_reason(worker_id, language, level)
            passed = self._passed(worker_id, language, level)
            last = self._repos.sessions.latest_exam(worker_id, language, level)
            open_exam = next(
                (s for s in active if s.kind is SessionKind.EXAM and s.level == level), None
            )
            exam_reason = reason or self._sessions.exam_block_reason(worker_id, language, level)
            quests = []
            for item in scoped:
                quest = self._catalogue.get(item.quest_id)
                session = next((s for s in active if s.roadmap_item_id == item.id), None)
                quests.append(
                    {
                        **asdict(item),
                        "title": quest.title,
                        "brief": quest.brief,
                        "skills": list(quest.skills),
                        "available": reason is None and item.status is RoadmapStatus.PENDING,
                        "session_id": session.id if session else None,
                    }
                )
            completed, total = _progress_counts(scoped)
            levels.append(
                {
                    "level": int(level),
                    "title": _TITLES[int(level)],
                    "goal": _GOALS[int(level)],
                    "unlocked": reason is None,
                    "lock_reason": reason,
                    "passed": passed,
                    "admin_approved": bool(
                        credential and credential.source == "admin" and credential.level >= level
                    ),
                    "completed": completed,
                    "total": total,
                    "quests": quests,
                    "exam": {
                        "title": "Final language assessment"
                        if int(level) == 3
                        else f"Level {int(level)} assessment",
                        "available": not passed and not exam_reason,
                        "reason": exam_reason,
                        "passed": passed,
                        "practice": self.practice,
                        "session_id": open_exam.id if open_exam else None,
                        "last_result": last.outcome if last else None,
                    },
                }
            )
        completed, total = _progress_counts(items)
        current = next((level["level"] for level in levels if not level["passed"]), 3)
        return {
            "worker_id": worker_id,
            "language": language,
            "current_level": current,
            "completed_quests": completed,
            "total_quests": total,
            "levels": levels,
            "practice": self.practice,
            "path_complete": self._passed(worker_id, language, SpeakingLevel.GUIDE),
            "verification_source": credential.source if credential else None,
            "badges": [
                asdict(b)
                for b in self._repos.badges.list_for_worker(worker_id)
                if b.language == language and b.is_active(self._clock())
            ],
            "weak_areas": self._repos.memory.weak_areas(worker_id),
            "next_step": asdict(step)
            if (step := self._repos.memory.latest_next_step(worker_id))
            else None,
        }
