"""The dependencies every agent needs, bundled and injected (no globals)."""

import random
from collections.abc import Callable
from dataclasses import dataclass, field
from datetime import date
from typing import Self

from skillvoyage.agents.base import EventLog
from skillvoyage.config import DEFAULT_MAX_AGENT_STEPS
from skillvoyage.llm.base import LLMClient
from skillvoyage.services.catalogue import QuestCatalogue
from skillvoyage.services.exams import ExamService
from skillvoyage.services.ranking import RankingService
from skillvoyage.services.roadmap import RoadmapService
from skillvoyage.services.scenarios import ScenarioLibrary
from skillvoyage.services.sessions import SessionService
from skillvoyage.storage.database import Database
from skillvoyage.storage.repositories import Repositories
from skillvoyage.tuning import Tuning


@dataclass(frozen=True, slots=True)
class AppContext:
    """Shared dependencies: model, shared memory, business services, clock."""

    llm: LLMClient
    repos: Repositories
    events: EventLog
    clock: Callable[[], date]
    exams: ExamService
    ranking: RankingService
    scenarios: ScenarioLibrary
    catalogue: QuestCatalogue
    roadmap: RoadmapService
    sessions: SessionService
    max_steps: int = DEFAULT_MAX_AGENT_STEPS
    tuning: Tuning = field(default_factory=Tuning)

    @classmethod
    def create(
        cls,
        llm: LLMClient,
        db: Database,
        *,
        events: EventLog | None = None,
        clock: Callable[[], date] = date.today,
        max_steps: int = DEFAULT_MAX_AGENT_STEPS,
        tuning: Tuning | None = None,
        rng: random.Random | None = None,
    ) -> Self:
        """Wire repositories and services around one database and one model."""
        repos = Repositories.create(db)
        scenarios = ScenarioLibrary.load()
        catalogue = QuestCatalogue.load()
        roadmap = RoadmapService(repos, catalogue)
        return cls(
            llm=llm,
            repos=repos,
            events=events or repos.memory,
            clock=clock,
            exams=ExamService(repos, clock),
            ranking=RankingService(repos, clock),
            scenarios=scenarios,
            catalogue=catalogue,
            roadmap=roadmap,
            sessions=SessionService(repos, scenarios, roadmap, clock, rng),
            max_steps=max_steps,
            tuning=tuning or Tuning(),
        )
