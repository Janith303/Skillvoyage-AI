"""Lookup table of specialist agents the Coach Planner can delegate to."""

from collections.abc import Callable

from skillvoyage.agents import match_ranking, skill_profiler, speaking_partner, speech_coach
from skillvoyage.agents.base import Agent
from skillvoyage.agents.context import AppContext
from skillvoyage.errors import ValidationError

SPECIALIST_BUILDERS: dict[str, Callable[[AppContext], Agent]] = {
    skill_profiler.NAME: skill_profiler.build,
    speaking_partner.NAME: speaking_partner.build,
    speech_coach.NAME: speech_coach.build,
    match_ranking.NAME: match_ranking.build,
}

SPECIALIST_NAMES: tuple[str, ...] = tuple(SPECIALIST_BUILDERS)


def build_specialist(name: str, ctx: AppContext) -> Agent:
    """Create a specialist agent by name.

    Raises:
        ValidationError: If the name is not a known specialist.
    """
    builder = SPECIALIST_BUILDERS.get(name)
    if builder is None:
        msg = f"Unknown agent {name!r}. Choose one of: {', '.join(SPECIALIST_NAMES)}"
        raise ValidationError(msg)
    return builder(ctx)
