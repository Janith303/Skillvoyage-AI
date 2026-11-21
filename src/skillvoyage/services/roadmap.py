"""A worker's personal roadmap: build it, extend it, work through it."""

from typing import Any

from skillvoyage.domain.learning import RoadmapItem, RoadmapStatus
from skillvoyage.domain.models import SpeakingLevel, TargetLanguage
from skillvoyage.errors import ValidationError
from skillvoyage.services.catalogue import QuestCatalogue
from skillvoyage.storage.repositories import Repositories

_TOP_LEVEL = max(SpeakingLevel)


class RoadmapService:
    """Rules for roadmaps. The Coach Planner decides; this class keeps the data consistent."""

    def __init__(self, repos: Repositories, catalogue: QuestCatalogue) -> None:
        self._repos = repos
        self._catalogue = catalogue

    def build(
        self,
        worker_id: int,
        language: TargetLanguage,
        start_level: SpeakingLevel,
        reason: str,
        added_by: str,
    ) -> list[RoadmapItem]:
        """Create a roadmap from ``start_level`` up to the top level for the worker's job.

        Any items still pending for that language are skipped first, so planning again replaces
        the old plan. Finished items are kept as history.

        Raises:
            ValidationError: If the catalogue has no quests for this job from that level up.
        """
        worker = self._repos.workers.get(worker_id)
        for item in self._repos.roadmap.list(worker_id, language):
            if item.status is RoadmapStatus.PENDING:
                self._repos.roadmap.set_status(item.id, RoadmapStatus.SKIPPED)
        _, highest = self._repos.roadmap.position_bounds(worker_id, language)
        position = highest + 1
        created: list[RoadmapItem] = []
        for level in SpeakingLevel:
            if level < start_level:
                continue
            for quest in self._catalogue.for_job(worker.job, level):
                created.append(
                    self._repos.roadmap.add(
                        worker_id, language, level, quest.id, position, reason, added_by
                    )
                )
                position += 1
        if not created:
            msg = f"No quests for a {worker.job.value} from level {int(start_level)} up"
            raise ValidationError(msg)
        return created

    def insert_quest(
        self,
        worker_id: int,
        language: TargetLanguage,
        quest_id: str,
        reason: str,
        added_by: str,
    ) -> RoadmapItem:
        """Put a quest at the front of the roadmap (for example after a weak review)."""
        self._repos.workers.get(worker_id)
        quest = self._catalogue.get(quest_id)
        lowest, _ = self._repos.roadmap.position_bounds(worker_id, language)
        return self._repos.roadmap.add(
            worker_id, language, quest.level, quest.id, lowest - 1, reason, added_by
        )

    def next_item(self, worker_id: int, language: TargetLanguage) -> RoadmapItem | None:
        """Return the next pending item."""
        return self._repos.roadmap.next_pending(worker_id, language)

    def skip(self, item_id: int) -> RoadmapItem:
        """Skip a pending item (for example a quest the worker has clearly mastered)."""
        item = self._repos.roadmap.get(item_id)
        if item.status is not RoadmapStatus.PENDING:
            msg = f"Roadmap item {item_id} is {item.status.value}, not pending"
            raise ValidationError(msg)
        self._repos.roadmap.set_status(item_id, RoadmapStatus.SKIPPED)
        return self._repos.roadmap.get(item_id)

    def complete(self, item_id: int) -> None:
        """Mark an item done."""
        self._repos.roadmap.set_status(item_id, RoadmapStatus.DONE)

    def record_attempt(self, item_id: int) -> None:
        """Count a failed try; the item stays pending."""
        self._repos.roadmap.add_attempt(item_id)

    def exam_ready(self, worker_id: int, language: TargetLanguage, level: SpeakingLevel) -> bool:
        """True when the level has finished quests and nothing at or below it is pending."""
        items = self._repos.roadmap.list(worker_id, language)
        has_done = any(i.level == level and i.status is RoadmapStatus.DONE for i in items)
        has_pending = any(i.level <= level and i.status is RoadmapStatus.PENDING for i in items)
        return has_done and not has_pending

    def summary(self, worker_id: int, language: TargetLanguage) -> list[dict[str, Any]]:
        """Return the roadmap as plain data for agents and screens."""
        return [
            {
                "item_id": i.id,
                "quest_id": i.quest_id,
                "title": self._catalogue.get(i.quest_id).title,
                "level": int(i.level),
                "status": i.status.value,
                "attempts": i.attempts,
                "added_by": i.added_by,
                "reason": i.reason,
            }
            for i in self._repos.roadmap.list(worker_id, language)
        ]
