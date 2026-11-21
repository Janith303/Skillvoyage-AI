"""The fixed exam rubric. The model judges each criterion; this code does the arithmetic."""

from collections.abc import Mapping
from dataclasses import dataclass
from typing import Final

from skillvoyage.config import PASS_MARK
from skillvoyage.errors import ValidationError


@dataclass(frozen=True, slots=True)
class RubricCriterion:
    """One graded aspect of a spoken answer and its weight in points."""

    name: str
    points: float
    description: str


RUBRIC: Final[tuple[RubricCriterion, ...]] = (
    RubricCriterion("comprehensibility", 30, "A tourist can understand what was said"),
    RubricCriterion("accuracy", 25, "Words and grammar are correct for the situation"),
    RubricCriterion("politeness", 15, "Greets, thanks and addresses the tourist appropriately"),
    RubricCriterion("task_completion", 20, "The tourist's need was actually solved"),
    RubricCriterion("fluency", 10, "Speaks without long pauses"),
)

CRITERIA_NAMES: Final[tuple[str, ...]] = tuple(c.name for c in RUBRIC)
MAX_SCORE: Final[float] = sum(c.points for c in RUBRIC)


def total_score(criteria: Mapping[str, float]) -> float:
    """Combine per-criterion ratings (each 0.0 to 1.0) into a score out of 100.

    Raises:
        ValidationError: If a criterion is missing, unknown, or outside 0-1.
    """
    missing = set(CRITERIA_NAMES) - criteria.keys()
    unknown = criteria.keys() - set(CRITERIA_NAMES)
    if missing or unknown:
        msg = f"Rubric mismatch. Missing: {sorted(missing)}; unknown: {sorted(unknown)}"
        raise ValidationError(msg)
    total = 0.0
    for criterion in RUBRIC:
        rating = criteria[criterion.name]
        if not 0.0 <= rating <= 1.0:
            msg = f"Rating for {criterion.name!r} must be between 0 and 1, got {rating}"
            raise ValidationError(msg)
        total += criterion.points * rating
    return round(total, 1)


def is_pass(score: float) -> bool:
    """Return True if the score reaches the pass mark."""
    return score >= PASS_MARK
