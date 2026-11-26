"""The quest catalogue: what a worker can practise, by job and level."""

import json
from collections.abc import Sequence
from importlib import resources
from typing import Self

from skillvoyage.domain.learning import Quest
from skillvoyage.domain.models import JobType, SpeakingLevel
from skillvoyage.errors import NotFoundError


class QuestCatalogue:
    """Read-only list of quests, loaded from ``data/quests.json``."""

    def __init__(self, quests: Sequence[Quest]) -> None:
        self._quests = {q.id: q for q in quests}

    @classmethod
    def load(cls) -> Self:
        """Load the bundled quest file."""
        text = resources.files("skillvoyage").joinpath("data/quests.json").read_text("utf-8")
        return cls(
            [
                Quest(
                    id=item["id"],
                    title=item["title"],
                    level=SpeakingLevel(item["level"]),
                    brief=item["brief"],
                    skills=tuple(item["skills"]),
                    jobs=tuple(JobType(j) for j in item["jobs"]),
                )
                for item in json.loads(text)["quests"]
            ]
        )

    def get(self, quest_id: str) -> Quest:
        """Return a quest or raise ``NotFoundError``."""
        quest = self._quests.get(quest_id)
        if quest is None:
            msg = f"Quest {quest_id!r} not found"
            raise NotFoundError(msg)
        return quest

    def for_job(self, job: JobType, level: SpeakingLevel) -> list[Quest]:
        """Return the quests at a level that suit a job, in catalogue order."""
        if job is JobType.OTHER:
            return [q for q in self._quests.values() if q.level == level and not q.jobs]
        return [
            q for q in self._quests.values() if q.level == level and (not q.jobs or job in q.jobs)
        ]

    def search(self, tag: str, level: SpeakingLevel | None = None) -> list[Quest]:
        """Find quests whose title or skills mention a weakness such as "directions"."""
        needle = tag.strip().lower()
        return [
            q
            for q in self._quests.values()
            if (level is None or q.level == level)
            and (needle in q.title.lower() or any(needle in s for s in q.skills))
        ]
