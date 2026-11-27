"""Administrator-controlled guide verification without fabricating exams or learning history."""

from collections.abc import Callable
from dataclasses import asdict
from datetime import date, timedelta
from typing import Any

from skillvoyage.domain.accounts import Administrator
from skillvoyage.domain.models import JobType, SpeakingLevel, SupportLanguage, TargetLanguage
from skillvoyage.errors import AuthorizationError, ValidationError
from skillvoyage.services.directory import GuideDirectory
from skillvoyage.storage.repositories import Repositories


class GuideAdministration:
    """Grant, adjust and revoke per-language guide verification with an immutable audit trail."""

    def __init__(self, repos: Repositories, clock: Callable[[], date]) -> None:
        self._repos, self._clock = repos, clock

    def _require_admin(self, actor: Administrator) -> None:
        if not isinstance(actor, Administrator):
            raise AuthorizationError("A dedicated administrator session is required.")
        current = self._repos.administrators.get(actor.id)
        if not current.enabled:
            raise AuthorizationError("Only an active administrator can manage guide verification.")

    def view(self, actor: Administrator, worker_id: int) -> dict[str, Any]:
        """Describe a worker's live verification, learning progress and administrative history."""
        self._require_admin(actor)
        worker = self._repos.workers.get(worker_id)
        account = next(
            (a for a in self._repos.accounts.list_all() if a.worker_id == worker_id), None
        )
        return {
            "worker": asdict(worker),
            "account": asdict(account) if account else None,
            "publicly_listed": GuideDirectory(self._repos, self._clock).visible(worker_id),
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

    def list_guides(self, actor: Administrator) -> list[dict[str, Any]]:
        """Include linked SkillVoyage workers and legacy guides in one administration directory."""
        self._require_admin(actor)
        return [self.view(actor, worker.id) for worker in self._repos.workers.list_all()]

    def activate(
        self,
        actor: Administrator,
        account_id: int,
        job: JobType,
        town: str,
        language: TargetLanguage,
        level: SpeakingLevel,
        reason: str,
        validity_days: int = 365,
    ) -> dict[str, Any]:
        """Approve a registered learner without requiring every onboarding or exam step."""
        self._require_admin(actor)
        account = self._repos.accounts.get(account_id)
        if account.role != "guide" or not account.enabled:
            raise ValidationError("Choose an active registered guide account.")
        if not town.strip() or len(town.strip()) > 80:
            raise ValidationError("Enter the guide's service town (up to 80 characters).")
        if not reason.strip() or len(reason.strip()) > 500 or not 1 <= validity_days <= 365:
            raise ValidationError("Give a reason and a validity period between 1 and 365 days.")
        if account.worker_id is None:
            worker = self._repos.workers.add(
                account.name, job, town.strip(), SupportLanguage.ENGLISH
            )
            account = self._repos.accounts.link_worker(account.id, worker.id)
        else:
            self._repos.workers.update_work(account.worker_id, job, town.strip())
        assert account.worker_id is not None
        return self.adjust(actor, account.worker_id, language, level, reason, validity_days)

    def adjust(
        self,
        actor: Administrator,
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
