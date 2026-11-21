"""Per-agent tuning loaded from ``agents.toml``: change behaviour without touching code.

Example::

    [defaults]
    temperature = 0.3

    [agents.coach_planner]
    temperature = 0.1
    max_steps = 10
    extra_instructions = "Always explain your decision in one sentence."
"""

import tomllib
from collections.abc import Mapping
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Self

from skillvoyage.errors import ConfigurationError

_ALLOWED_KEYS = frozenset({"temperature", "max_steps", "extra_instructions"})
_MAX_TEMPERATURE = 2.0


@dataclass(frozen=True, slots=True)
class AgentTuning:
    """Knobs for one agent. ``None`` / empty means "use the platform default"."""

    temperature: float | None = None
    max_steps: int | None = None
    extra_instructions: str = ""

    @classmethod
    def from_mapping(cls, where: str, raw: Mapping[str, Any]) -> Self:
        """Validate one TOML table; unknown keys are errors so typos are caught early."""
        unknown = set(raw) - _ALLOWED_KEYS
        if unknown:
            msg = (
                f"{where}: unknown tuning keys {sorted(unknown)}; allowed: {sorted(_ALLOWED_KEYS)}"
            )
            raise ConfigurationError(msg)
        temperature = raw.get("temperature")
        if temperature is not None and not (
            isinstance(temperature, int | float) and 0 <= temperature <= _MAX_TEMPERATURE
        ):
            msg = f"{where}: temperature must be a number from 0 to {_MAX_TEMPERATURE}"
            raise ConfigurationError(msg)
        max_steps = raw.get("max_steps")
        if max_steps is not None and not (isinstance(max_steps, int) and max_steps >= 1):
            msg = f"{where}: max_steps must be an integer of at least 1"
            raise ConfigurationError(msg)
        extra = raw.get("extra_instructions", "")
        if not isinstance(extra, str):
            msg = f"{where}: extra_instructions must be text"
            raise ConfigurationError(msg)
        return cls(
            temperature=None if temperature is None else float(temperature),
            max_steps=max_steps,
            extra_instructions=extra.strip(),
        )

    def merged_over(self, base: "AgentTuning") -> "AgentTuning":
        """Return this tuning with any unset value taken from ``base``."""
        return AgentTuning(
            temperature=self.temperature if self.temperature is not None else base.temperature,
            max_steps=self.max_steps if self.max_steps is not None else base.max_steps,
            extra_instructions="\n".join(
                part for part in (base.extra_instructions, self.extra_instructions) if part
            ),
        )


@dataclass(frozen=True, slots=True)
class Tuning:
    """Tuning for every agent: shared defaults plus per-agent overrides."""

    defaults: AgentTuning = field(default_factory=AgentTuning)
    agents: Mapping[str, AgentTuning] = field(default_factory=dict)

    def for_agent(self, name: str) -> AgentTuning:
        """Return the effective tuning for an agent (its own values over the defaults)."""
        own = self.agents.get(name)
        return self.defaults if own is None else own.merged_over(self.defaults)

    @classmethod
    def load(cls, path: str | Path) -> Self:
        """Read a tuning file; a missing file means "all defaults".

        Raises:
            ConfigurationError: If the file is not valid TOML or contains invalid values.
        """
        file = Path(path)
        if not file.is_file():
            return cls()
        try:
            data = tomllib.loads(file.read_text(encoding="utf-8"))
        except tomllib.TOMLDecodeError as exc:
            msg = f"{file}: invalid TOML: {exc}"
            raise ConfigurationError(msg) from exc
        defaults = AgentTuning.from_mapping("[defaults]", data.get("defaults", {}))
        agents = {
            name: AgentTuning.from_mapping(f"[agents.{name}]", table)
            for name, table in data.get("agents", {}).items()
        }
        return cls(defaults=defaults, agents=agents)
