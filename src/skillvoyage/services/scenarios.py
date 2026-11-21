"""The library of role-play situations the AI tourist can play."""

import json
from importlib import resources

from skillvoyage.domain.models import JobType, Scenario, SpeakingLevel, TargetLanguage
from skillvoyage.errors import NotFoundError


class ScenarioLibrary:
    """Read-only catalogue of scenarios, loaded from ``data/scenarios.json``."""

    def __init__(self, scenarios: list[Scenario]) -> None:
        self._scenarios = list(scenarios)

    @classmethod
    def load(cls) -> "ScenarioLibrary":
        """Load the bundled scenario file."""
        text = resources.files("skillvoyage").joinpath("data/scenarios.json").read_text("utf-8")
        scenarios = [
            Scenario(
                id=item["id"],
                job=JobType(item["job"]),
                level=SpeakingLevel(item["level"]),
                language=TargetLanguage(item["language"]),
                situation=item["situation"],
                tourist_opening=item["tourist_opening"],
            )
            for item in json.loads(text)["scenarios"]
        ]
        return cls(scenarios)

    def get(self, scenario_id: str) -> Scenario:
        """Return a scenario by id or raise ``NotFoundError``."""
        for scenario in self._scenarios:
            if scenario.id == scenario_id:
                return scenario
        msg = f"Scenario {scenario_id!r} not found"
        raise NotFoundError(msg)

    def find(self, job: JobType, language: TargetLanguage, level: SpeakingLevel) -> list[Scenario]:
        """Return scenarios matching job, language and level exactly."""
        return [
            s
            for s in self._scenarios
            if s.job == job and s.language == language and s.level == level
        ]
