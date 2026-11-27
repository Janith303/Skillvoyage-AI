"""Project-specific exceptions."""


class SkillVoyageError(Exception):
    """Base class for all expected SkillVoyage errors."""


class ConfigurationError(SkillVoyageError):
    """Required configuration (for example an API key) is missing or invalid."""


class AuthenticationError(SkillVoyageError):
    """An active authenticated session is required."""


class AuthorizationError(SkillVoyageError):
    """The signed-in account does not own this resource or role."""


class NotFoundError(SkillVoyageError):
    """A requested record does not exist."""


class ValidationError(SkillVoyageError):
    """Input failed a business-rule or schema check."""


class LLMError(SkillVoyageError):
    """A language-model provider call failed or returned unusable output."""


class AudioError(SkillVoyageError):
    """Speech-to-text or text-to-speech failed or received unusable audio."""


class AgentLoopError(SkillVoyageError):
    """An agent exceeded its step budget without producing a final answer."""
