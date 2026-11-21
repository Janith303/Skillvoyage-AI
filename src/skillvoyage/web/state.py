"""Builds what the screens need: a database, the agents, and the learning platform."""

from dataclasses import dataclass
from datetime import date

from skillvoyage.agents import AppContext
from skillvoyage.config import Settings
from skillvoyage.llm.base import LLMClient
from skillvoyage.llm.factory import build_llm
from skillvoyage.llm.stub import StubLLM
from skillvoyage.orchestrator import LearningPlatform
from skillvoyage.storage import Database
from skillvoyage.storage.seed import seed_demo_data
from skillvoyage.tuning import Tuning


@dataclass(frozen=True, slots=True)
class AppState:
    """Everything one browser session needs. ``live`` is True only when a real model is used."""

    ctx: AppContext
    platform: LearningPlatform
    live: bool


def live_available() -> bool:
    """True when at least one provider key is set in ``.env``."""
    return bool(Settings.from_env().providers)


def build_state(*, use_live: bool, today: date | None = None) -> AppState:
    """Create a fresh database with synthetic workers and wire the agents to a model.

    Raises:
        ConfigurationError: If ``use_live`` is requested but no provider key is set.
    """
    settings = Settings.from_env()
    llm: LLMClient = build_llm(settings) if use_live else StubLLM()
    # Streamlit may run each rerun on a different thread, so the connection must allow that.
    db = Database(":memory:", check_same_thread=False)
    day = today or date.today()
    ctx = AppContext.create(llm, db, clock=lambda: day, tuning=Tuning.load(settings.tuning_path))
    seed_demo_data(ctx.repos, day)
    return AppState(ctx=ctx, platform=LearningPlatform(ctx), live=use_live)
