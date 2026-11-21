"""Transparent worker ranking (proposal Table 11). No paid boosts: every input is earned."""

from collections.abc import Callable
from datetime import date
from typing import Final

from skillvoyage.config import RankingWeights
from skillvoyage.domain.models import RankedWorker, SpeakingLevel, TargetLanguage
from skillvoyage.storage.repositories import Repositories

_MAX_RATING: Final[float] = 5.0
_PRIOR_RATING: Final[float] = 3.5
_PRIOR_WEIGHT: Final[int] = 3
"""Counts as three imaginary 3.5-star reviews, so one review cannot dominate a rating."""
_QUESTS_FOR_FULL_LEARNING_SCORE: Final[int] = 10
_NEUTRAL_RELIABILITY: Final[float] = 0.5
_TOP_LEVEL: Final[int] = int(max(SpeakingLevel))


class RankingService:
    """Ranks verified workers for a language and explains each score."""

    def __init__(
        self,
        repos: Repositories,
        clock: Callable[[], date],
        weights: RankingWeights | None = None,
    ) -> None:
        self._repos = repos
        self._clock = clock
        self._weights = weights or RankingWeights()

    def _review_score(self, worker_id: int) -> float:
        ratings = [r.rating for r in self._repos.reviews.list_for_worker(worker_id)]
        smoothed = (sum(ratings) + _PRIOR_RATING * _PRIOR_WEIGHT) / (len(ratings) + _PRIOR_WEIGHT)
        return smoothed / _MAX_RATING

    def _learning_score(self, worker_id: int, language: TargetLanguage) -> float:
        progress = self._repos.progress.get(worker_id, language)
        completed = progress.quests_completed if progress else 0
        return min(1.0, completed / _QUESTS_FOR_FULL_LEARNING_SCORE)

    def _reliability_score(self, worker_id: int) -> float:
        total, on_time = self._repos.bookings.reliability_counts(worker_id)
        return on_time / total if total else _NEUTRAL_RELIABILITY

    def score_worker(self, worker_id: int, language: TargetLanguage) -> RankedWorker | None:
        """Score one worker, or return None if they hold no active badge in the language."""
        level = self._repos.badges.highest_active_level(worker_id, language, self._clock())
        if level is None:
            return None
        weights = self._weights
        parts = {
            "verified_level": int(level) / _TOP_LEVEL,
            "reviews": self._review_score(worker_id),
            "learning": self._learning_score(worker_id, language),
            "reliability": self._reliability_score(worker_id),
        }
        score = (
            weights.verified_level * parts["verified_level"]
            + weights.reviews * parts["reviews"]
            + weights.learning * parts["learning"]
            + weights.reliability * parts["reliability"]
        )
        return RankedWorker(
            worker=self._repos.workers.get(worker_id),
            language=language,
            verified_level=level,
            score=round(score, 3),
            breakdown={name: round(value, 3) for name, value in parts.items()},
        )

    def rank(self, language: TargetLanguage, town: str | None = None) -> list[RankedWorker]:
        """Return verified workers for a language, best first, optionally limited to a town."""
        ids = self._repos.badges.worker_ids_with_active_badge(language, self._clock())
        ranked = [r for wid in ids if (r := self.score_worker(wid, language)) is not None]
        if town:
            ranked = [r for r in ranked if r.worker.town.lower() == town.lower()]
        return sorted(ranked, key=lambda r: r.score, reverse=True)
