"""Season-aware demand, computed from the 2025 arrival data in the proposal (Table 7).

Monthly figures were not published per month here, so demand is modelled as an even split
inside the November-March window and an even split of the rest across the other seven months.
"""

from dataclasses import dataclass
from datetime import date
from typing import Final

from skillvoyage.domain.models import TargetLanguage

SEASON_MONTHS: Final[frozenset[int]] = frozenset({11, 12, 1, 2, 3})
_OFF_SEASON_MONTH_COUNT: Final[int] = 12 - len(SEASON_MONTHS)
DEFAULT_WINDOW_MONTHS: Final[int] = 3


@dataclass(frozen=True, slots=True)
class MarketProfile:
    """2025 arrivals for one source market."""

    language: TargetLanguage
    annual_arrivals: int
    season_arrivals: int
    """Arrivals during November-March."""


MARKETS: Final[tuple[MarketProfile, ...]] = (
    MarketProfile(TargetLanguage.RUSSIAN, 186_580, 146_508),
    MarketProfile(TargetLanguage.GERMAN, 147_966, 81_426),
    MarketProfile(TargetLanguage.CHINESE, 132_035, 59_094),
)


@dataclass(frozen=True, slots=True)
class SeasonScore:
    """Expected tourist demand for a language over the coming window."""

    language: TargetLanguage
    expected_arrivals: int
    share: float
    """Fraction of the three markets' combined expected arrivals."""


def expected_monthly_arrivals(market: MarketProfile, month: int) -> float:
    """Return modelled arrivals for one market in a calendar month (1-12)."""
    if not 1 <= month <= 12:
        msg = f"month must be 1-12, got {month}"
        raise ValueError(msg)
    if month in SEASON_MONTHS:
        return market.season_arrivals / len(SEASON_MONTHS)
    return (market.annual_arrivals - market.season_arrivals) / _OFF_SEASON_MONTH_COUNT


def season_priority(today: date, window_months: int = DEFAULT_WINDOW_MONTHS) -> list[SeasonScore]:
    """Rank languages by expected demand over the current month and the next ones.

    Learning takes weeks, so workers should prepare for the season that is arriving,
    not only the one happening today.
    """
    if window_months < 1:
        msg = "window_months must be at least 1"
        raise ValueError(msg)
    months = [(today.month - 1 + offset) % 12 + 1 for offset in range(window_months)]
    totals = {
        market.language: sum(expected_monthly_arrivals(market, m) for m in months)
        for market in MARKETS
    }
    grand_total = sum(totals.values())
    scores = [
        SeasonScore(language, round(total), total / grand_total)
        for language, total in totals.items()
    ]
    return sorted(scores, key=lambda s: s.expected_arrivals, reverse=True)
