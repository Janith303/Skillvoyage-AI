"""Application settings and business constants.

This is the only module that reads environment variables.
"""

import os
from dataclasses import dataclass, field
from typing import Final, Literal, Self

from dotenv import load_dotenv

from skillvoyage.errors import ConfigurationError

PASS_MARK: Final[float] = 75.0
"""Minimum exam score (out of 100) required to earn a badge."""

BADGE_VALIDITY_DAYS: Final[int] = 365
"""Badges expire after 12 months so workers return for refresher quests."""

DEFAULT_MAX_AGENT_STEPS: Final[int] = 8

SttKind = Literal["chat", "whisper"]
"""How a provider transcribes: a multimodal chat model, or a Whisper-style endpoint."""


@dataclass(frozen=True, slots=True)
class WebSettings:
    """Browser identity settings shared by the local worker and tourist sites."""

    allowed_origins: tuple[str, ...] = (
        "http://localhost:5173",
        "http://localhost:5174",
        "http://127.0.0.1:5173",
        "http://127.0.0.1:5174",
    )
    secure_cookies: bool = False
    admin_origins: tuple[str, ...] = ("http://localhost:5175", "http://127.0.0.1:5175")
    admin_username: str = "admin"
    admin_password: str = field(default="admin123", repr=False)

    @classmethod
    def from_env(cls) -> Self:
        """Use explicit production origins and HTTPS cookies when configured."""
        load_dotenv()
        defaults = cls()
        origins = os.getenv("WEB_ALLOWED_ORIGINS", ",".join(defaults.allowed_origins))
        return cls(
            allowed_origins=tuple(
                origin.strip() for origin in origins.split(",") if origin.strip()
            ),
            secure_cookies=os.getenv("WEB_SECURE_COOKIES", "0") == "1",
            admin_origins=tuple(
                origin.strip()
                for origin in os.getenv(
                    "ADMIN_ALLOWED_ORIGINS", ",".join(defaults.admin_origins)
                ).split(",")
                if origin.strip()
            ),
            admin_username=os.getenv("ADMIN_USERNAME", "admin"),
            admin_password=os.getenv("ADMIN_PASSWORD", "admin123"),
        )


@dataclass(frozen=True, slots=True)
class RankingWeights:
    """Weights of the four ranking factors; they must sum to 1."""

    verified_level: float = 0.40
    reviews: float = 0.30
    learning: float = 0.15
    reliability: float = 0.15

    def __post_init__(self) -> None:
        """Reject weights that do not sum to 1."""
        total = self.verified_level + self.reviews + self.learning + self.reliability
        if abs(total - 1.0) > 1e-9:
            msg = f"Ranking weights must sum to 1, got {total}"
            raise ConfigurationError(msg)


@dataclass(frozen=True, slots=True)
class ProviderSettings:
    """Connection details for one OpenAI-compatible provider (chat and optionally speech)."""

    name: str
    api_key: str
    base_url: str
    model: str
    stt_kind: SttKind | None = None
    stt_model: str = ""


@dataclass(frozen=True, slots=True)
class _ProviderDefaults:
    name: str
    key_var: str
    model_var: str
    default_model: str
    base_url: str
    stt_kind: SttKind | None
    stt_model_var: str
    default_stt_model: str
    """Empty means: reuse the chat model (multimodal models transcribe through chat)."""


# Model IDs change often; override them with the *_MODEL variables in .env.
_PROVIDERS: Final[tuple[_ProviderDefaults, ...]] = (
    _ProviderDefaults(
        "gemini",
        "GEMINI_API_KEY",
        "GEMINI_MODEL",
        "gemini-3.8-flash",
        "https://generativelanguage.googleapis.com/v1beta/openai/",
        "chat",
        "GEMINI_STT_MODEL",
        "",
    ),
    _ProviderDefaults(
        "groq",
        "GROQ_API_KEY",
        "GROQ_MODEL",
        "openai/gpt-oss-120b",
        "https://api.groq.com/openai/v1",
        "whisper",
        "GROQ_STT_MODEL",
        "whisper-large-v3-turbo",
    ),
    _ProviderDefaults(
        "qwen",
        "DASHSCOPE_API_KEY",
        "QWEN_MODEL",
        "qwen3-max",
        "https://dashscope-intl.aliyuncs.com/compatible-mode/v1",
        None,
        "",
        "",
    ),
    _ProviderDefaults(
        "openrouter",
        "OPENROUTER_API_KEY",
        "OPENROUTER_MODEL",
        "nvidia/nemotron-3.5-lightning:free",
        "https://openrouter.ai/api/v1",
        None,
        "",
        "",
    ),
)


@dataclass(frozen=True, slots=True)
class Settings:
    """All runtime settings, built once at start-up."""

    db_path: str
    providers: tuple[ProviderSettings, ...]
    max_agent_steps: int = DEFAULT_MAX_AGENT_STEPS
    tuning_path: str = "agents.toml"
    tts_cache_dir: str = "cache/tts"
    llm_min_interval: float = 0.0
    show_draft_knowledge: bool = False
    """Demo only: show routes a local guide has not verified yet (the assistant then says so)."""
    """Seconds between model calls. Free tiers allow only a few calls per minute."""

    @classmethod
    def from_env(cls) -> Self:
        """Read settings from the environment (and a local ``.env`` file if present).

        Providers without an API key are skipped; order follows ``LLM_PROVIDER_ORDER``.
        """
        load_dotenv()
        order = [
            item.strip()
            for item in os.getenv("LLM_PROVIDER_ORDER", "gemini,openrouter,groq,qwen").split(",")
            if item.strip()
        ]
        by_name = {p.name: p for p in _PROVIDERS}
        providers: list[ProviderSettings] = []
        for name in order:
            defaults = by_name.get(name)
            if defaults is None:
                msg = f"Unknown provider in LLM_PROVIDER_ORDER: {name!r}"
                raise ConfigurationError(msg)
            api_key = os.getenv(defaults.key_var, "").strip()
            if not api_key:
                continue
            model = os.getenv(defaults.model_var, "").strip() or defaults.default_model
            stt_model = ""
            if defaults.stt_kind is not None:
                configured = os.getenv(defaults.stt_model_var, "").strip()
                stt_model = configured or defaults.default_stt_model or model
            providers.append(
                ProviderSettings(
                    name, api_key, defaults.base_url, model, defaults.stt_kind, stt_model
                )
            )
        return cls(
            db_path=os.getenv("SKILLVOYAGE_DB", "skillvoyage.db"),
            providers=tuple(providers),
            tuning_path=os.getenv("SKILLVOYAGE_TUNING", "agents.toml"),
            tts_cache_dir=os.getenv("SKILLVOYAGE_TTS_CACHE", "cache/tts"),
            llm_min_interval=float(os.getenv("LLM_MIN_INTERVAL_SECONDS", "4") or "4"),
            show_draft_knowledge=os.getenv("SHOW_DRAFT_KNOWLEDGE", "").strip().lower()
            in {"1", "true", "yes"},
        )
