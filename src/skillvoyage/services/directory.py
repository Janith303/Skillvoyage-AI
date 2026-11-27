"""Public guide eligibility, shared by search, profiles and new bookings."""

from collections.abc import Callable
from datetime import date

from skillvoyage.domain.models import SpeakingLevel, TargetLanguage
from skillvoyage.storage.repositories import Repositories

MINIMUM_PUBLIC_LEVEL = SpeakingLevel.HELPER


class GuideDirectory:
    """Publish enabled, listed guide accounts with a current Level 2 or higher badge."""

    def __init__(self, repos: Repositories, clock: Callable[[], date]) -> None:
        self._repos, self._clock = repos, clock

    def visible(self, worker_id: int, language: TargetLanguage | None = None) -> bool:
        """Check live credentials; expired or revoked verification never qualifies."""
        if not self._repos.accounts.public_worker(worker_id):
            return False
        languages = [language] if language else list(TargetLanguage)
        return any(
            (self._repos.badges.highest_active_level(worker_id, item, self._clock()) or 0)
            >= MINIMUM_PUBLIC_LEVEL
            for item in languages
        )
