"""Business rules that must hold regardless of what any model says."""

from datetime import date, timedelta

import pytest

from skillvoyage.config import RankingWeights
from skillvoyage.domain.models import SpeakingLevel, TargetLanguage
from skillvoyage.errors import ConfigurationError, NotFoundError, ValidationError
from skillvoyage.services.scoring import CRITERIA_NAMES, MAX_SCORE, is_pass, total_score
from skillvoyage.services.season import season_priority
from tests.conftest import TODAY

GOOD = {
    "comprehensibility": 0.9,
    "accuracy": 0.8,
    "politeness": 0.9,
    "task_completion": 0.85,
    "fluency": 0.7,
}


def test_rubric_adds_to_100():
    assert MAX_SCORE == 100


def test_total_score_matches_hand_calculation():
    assert total_score(GOOD) == 84.5


@pytest.mark.parametrize(("score", "expected"), [(74.9, False), (75.0, True), (100.0, True)])
def test_pass_mark_is_75(score, expected):
    assert is_pass(score) is expected


def test_rubric_rejects_missing_unknown_and_out_of_range():
    with pytest.raises(ValidationError):
        total_score(dict.fromkeys(CRITERIA_NAMES[:-1], 1.0))
    with pytest.raises(ValidationError):
        total_score({**GOOD, "charm": 1.0})
    with pytest.raises(ValidationError):
        total_score({**GOOD, "fluency": 1.5})


def test_ranking_weights_must_sum_to_one():
    with pytest.raises(ConfigurationError):
        RankingWeights(verified_level=0.5, reviews=0.5, learning=0.5, reliability=0.5)


def test_season_prefers_russian_in_late_november():
    ranking = season_priority(date(2026, 11, 21))
    assert ranking[0].language == TargetLanguage.RUSSIAN
    assert pytest.approx(sum(s.share for s in ranking)) == 1.0


def test_season_window_wraps_over_new_year_and_chinese_leads_off_season():
    assert season_priority(date(2026, 12, 15))[0].language == TargetLanguage.RUSSIAN
    # Chinese arrivals are spread across the year, so they lead outside Nov-Mar.
    assert season_priority(date(2026, 6, 15))[0].language == TargetLanguage.CHINESE


def test_failed_exam_issues_no_badge(make_ctx):
    ctx = make_ctx()
    result = ctx.exams.grade(
        1,
        TargetLanguage.GERMAN,
        SpeakingLevel.HELPER,
        {**GOOD, "accuracy": 0.0, "task_completion": 0.0},
    )
    assert not result.passed
    assert result.badge is None
    assert ctx.repos.badges.list_for_worker(1) == []


def test_passed_exam_issues_badge_that_expires_in_a_year(make_ctx):
    ctx = make_ctx()
    result = ctx.exams.grade(1, TargetLanguage.GERMAN, SpeakingLevel.HELPER, GOOD)
    assert result.passed
    assert result.badge is not None
    assert result.badge.expires_on == TODAY + timedelta(days=365)
    progress = ctx.repos.progress.get(1, TargetLanguage.GERMAN)
    assert progress is not None
    assert progress.verified_level == SpeakingLevel.HELPER


def test_grading_unknown_worker_fails(make_ctx):
    with pytest.raises(NotFoundError):
        make_ctx().exams.grade(999, TargetLanguage.GERMAN, SpeakingLevel.WELCOME, GOOD)


def test_ranking_orders_verified_workers_and_hides_unverified(make_ctx):
    ctx = make_ctx()
    ranked = ctx.ranking.rank(TargetLanguage.GERMAN, "Kandy")
    assert [r.worker.name for r in ranked] == ["Ruwan", "Chaminda"]  # Nimal has no badge yet
    ctx.exams.grade(1, TargetLanguage.GERMAN, SpeakingLevel.HELPER, GOOD)
    names = [r.worker.name for r in ctx.ranking.rank(TargetLanguage.GERMAN, "Kandy")]
    assert names == ["Ruwan", "Nimal", "Chaminda"]


def test_expired_badge_drops_out_of_ranking(make_ctx):
    ctx = make_ctx()
    assert ctx.ranking.rank(TargetLanguage.GERMAN)  # ranked today
    ctx.clock.today = TODAY + timedelta(days=366)  # every seeded badge is older than a year
    assert ctx.ranking.rank(TargetLanguage.GERMAN) == []
