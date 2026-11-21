import random
from datetime import date

import pytest

from skillvoyage.agents import AppContext
from skillvoyage.llm import LLMResponse, ScriptedLLM
from skillvoyage.storage import Database
from skillvoyage.storage.seed import seed_demo_data

TODAY = date(2026, 11, 21)


class FakeClock:
    """A settable clock so tests can move time forward."""

    def __init__(self, today: date) -> None:
        self.today = today

    def __call__(self) -> date:
        return self.today


@pytest.fixture
def make_ctx():
    """Build an AppContext with a scripted model and a seeded in-memory database."""

    def _make(replies: list[LLMResponse] | None = None, *, seed: bool = True) -> AppContext:
        ctx = AppContext.create(
            ScriptedLLM(replies or []),
            Database(":memory:"),
            clock=FakeClock(TODAY),
            rng=random.Random(0),
        )
        if seed:
            seed_demo_data(ctx.repos, TODAY)
        return ctx

    return _make
