"""Administrator-controlled guide verification without fabricating exams or learning history."""

from collections.abc import Callable
from dataclasses import asdict
from datetime import date, timedelta
from typing import Any

from skillvoyage.domain.accounts import Account
from skillvoyage.domain.models import SpeakingLevel, TargetLanguage
from skillvoyage.errors import AuthorizationError, ValidationError
from skillvoyage.storage.repositories import Repositories


class GuideAdministration:
    """Grant, adjust and revoke per-language guide verification with an immutable audit trail."""

    def __init__(self, repos: Repositories, clock: Callable[[], date]) -> None:
        self._repos, self._clock = repos, clock

    def _require_admin(self, actor: Account) -> None:
        current = self._repos.accounts.get(actor.id)
        if current.role != "admin" or not current.enabled:
            raise AuthorizationError("Only an active administrator can manage guide verification.")

    def view(self, actor: Account, worker_id: int) -> dict[str, Any]:
        """Describe a worker's live verification, learning progress and administrative history."""
        self._require_admin(actor)
        worker = self._repos.workers.get(worker_id)
        account = next(
            (a for a in self._repos.accounts.list_all() if a.worker_id == worker_id), None
        )
        return {
            "worker": asdict(worker),
            "account": asdict(account) if account else None,
            "languages": [
                {
                    "language": language.value,
                    "badge": asdict(badge)
                    if (
                        badge := self._repos.badges.highest_active_badge(
                            worker_id, language, self._clock()
                        )
                    )
                    else None,
                    "progress": asdict(progress)
                    if (progress := self._repos.progress.get(worker_id, language))
                    else None,
                }
                for language in TargetLanguage
            ],
            "history": self._repos.badges.admin_history(worker_id),
        }

    def list_guides(self, actor: Account) -> list[dict[str, Any]]:
        """Include linked SkillVoyage workers and legacy guides in one administration directory."""
        self._require_admin(actor)
        return [self.view(actor, worker.id) for worker in self._repos.workers.list_all()]

    def adjust(
        self,
        actor: Account,
        worker_id: int,
        language: TargetLanguage,
        level: SpeakingLevel | None,
        reason: str,
        validity_days: int = 365,
    ) -> dict[str, Any]:
        """Set or revoke verification while retaining exam and quest records."""
        self._require_admin(actor)
        self._repos.workers.get(worker_id)
        if level is not None and not isinstance(level, SpeakingLevel):
            raise ValidationError("Choose a verified level between 1 and 3.")
        reason = reason.strip()
        if not reason or len(reason) > 500:
            raise ValidationError("Please give a reason for this change (up to 500 characters).")
        if not 1 <= validity_days <= 365:
            raise ValidationError("Verification must be valid for between 1 and 365 days.")
        today = self._clock()
        expires = today + timedelta(days=validity_days) if level is not None else None
        self._repos.badges.admin_adjust(
            worker_id, language, level, actor.id, reason, today, expires
        )
        return self.view(actor, worker_id)
