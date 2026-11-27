"""Exam grading and badge issuing.

``ExamService.grade`` is the exam-earned badge path. Explicit admin approvals are separate.
"""

from collections.abc import Callable, Mapping
from datetime import date, timedelta

from skillvoyage.config import BADGE_VALIDITY_DAYS
from skillvoyage.domain.learning import SessionKind, SessionStatus
from skillvoyage.domain.models import ExamResult, SpeakingLevel, TargetLanguage
from skillvoyage.errors import ValidationError
from skillvoyage.services.scoring import is_pass, total_score
from skillvoyage.storage.repositories import Repositories


class ExamService:
    """Turns rubric ratings into a pass/fail decision, and a pass into a badge."""

    def __init__(
        self, repos: Repositories, clock: Callable[[], date], *, certify: bool = True
    ) -> None:
        self._repos = repos
        self._clock = clock
        self._certify = certify

    def grade_session(self, session_id: int, criteria: Mapping[str, float]) -> ExamResult:
        """Grade a finished exam session. This is the only path agents can use to earn a badge.

        Raises:
            ValidationError: If the session is not an ended, ungraded exam, or ratings are invalid.
        """
        session = self._repos.sessions.get(session_id)
        if session.kind is not SessionKind.EXAM:
            msg = f"Session {session_id} is not an exam"
            raise ValidationError(msg)
        if session.status is not SessionStatus.ENDED:
            msg = (
                f"Exam session {session_id} is {session.status.value}; "
                "only an ended exam can be graded"
            )
            raise ValidationError(msg)
        if session.language is None or session.level is None:
            msg = f"Exam session {session_id} has no language or level"
            raise ValidationError(msg)
        result = self.grade(session.worker_id, session.language, session.level, criteria)
        self._repos.sessions.set_outcome(
            session_id,
            {
                "passed": result.passed,
                "score": result.score,
                "breakdown": result.breakdown,
                "practice": not self._certify,
            },
        )
        self._repos.sessions.set_status(session_id, SessionStatus.FINALIZED)
        return result

    def grade(
        self,
        worker_id: int,
        language: TargetLanguage,
        level: SpeakingLevel,
        criteria: Mapping[str, float],
    ) -> ExamResult:
        """Grade an exam and, only if the score reaches the pass mark, issue a badge.

        Raises:
            NotFoundError: If the worker does not exist.
            ValidationError: If the rubric ratings are invalid.
        """
        self._repos.workers.get(worker_id)
        score = total_score(criteria)
        passed = is_pass(score)
        badge = None
        if passed and self._certify:
            today = self._clock()
            badge = self._repos.badges.issue(
                worker_id,
                language,
                level,
                score,
                today,
                today + timedelta(days=BADGE_VALIDITY_DAYS),
            )
            self._repos.progress.raise_verified(worker_id, language, level)
        return ExamResult(
            worker_id=worker_id,
            language=language,
            level=level,
            score=score,
            passed=passed,
            breakdown=dict(criteria),
            badge=badge,
        )
