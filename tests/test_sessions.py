"""Session engine and roadmap rules: what no model is allowed to bend."""

from datetime import timedelta

import pytest

from skillvoyage.domain.learning import (
    RoadmapStatus,
    SessionKind,
    SessionStatus,
    TurnAssessment,
)
from skillvoyage.domain.models import SpeakingLevel, TargetLanguage
from skillvoyage.errors import ValidationError
from skillvoyage.services.sessions import EXAM_TURN_SECONDS
from tests.conftest import TODAY

DE = TargetLanguage.GERMAN
L2 = SpeakingLevel.HELPER
GOOD = {
    "comprehensibility": 0.9,
    "accuracy": 0.8,
    "politeness": 0.9,
    "task_completion": 0.85,
    "fluency": 0.7,
}
BAD = dict.fromkeys(GOOD, 0.2)


def ready_roadmap(ctx, worker_id=1):
    """Build Nimal's roadmap and finish every level-2 quest."""
    ctx.roadmap.build(worker_id, DE, L2, "test", "test")
    for item in ctx.repos.roadmap.list(worker_id, DE):
        if item.level == L2:
            ctx.roadmap.complete(item.id)


def talk(ctx, session_id, answers=2):
    """Alternate agent and worker lines so a session has enough answers."""
    for i in range(answers):
        ctx.sessions.add_agent_turn(session_id, f"question {i}")
        ctx.sessions.add_worker_turn(session_id, f"answer {i}")


def test_roadmap_starts_at_placed_level_and_orders_levels(make_ctx):
    ctx = make_ctx()
    items = ctx.roadmap.build(1, DE, L2, "r", "t")
    assert [i.quest_id for i in items] == [
        "directions-l2",
        "transport-l2",
        "problems-l2",
        "history-l3",
        "complaints-l3",
        "emergency-l3",
    ]


def test_rebuilding_replaces_pending_items_but_keeps_history(make_ctx):
    ctx = make_ctx()
    first = ctx.roadmap.build(1, DE, L2, "r", "t")
    ctx.roadmap.complete(first[0].id)
    ctx.roadmap.build(1, DE, SpeakingLevel.GUIDE, "r2", "t")
    statuses = [i.status for i in ctx.repos.roadmap.list(1, DE)]
    assert statuses.count(RoadmapStatus.DONE) == 1
    assert statuses.count(RoadmapStatus.SKIPPED) == 5
    assert ctx.roadmap.next_item(1, DE).quest_id == "history-l3"


def test_inserted_quest_goes_to_the_front(make_ctx):
    ctx = make_ctx()
    ctx.roadmap.build(1, DE, L2, "r", "t")
    ctx.roadmap.insert_quest(1, DE, "greetings-l1", "extra", "t")
    assert ctx.roadmap.next_item(1, DE).quest_id == "greetings-l1"


def test_quest_needs_a_roadmap(make_ctx):
    with pytest.raises(ValidationError):
        make_ctx().sessions.start_quest(1, DE)


def test_turn_order_is_enforced(make_ctx):
    ctx = make_ctx()
    session = ctx.sessions.start_interview(1)
    with pytest.raises(ValidationError):
        ctx.sessions.add_worker_turn(session.id, "I speak first")
    ctx.sessions.add_agent_turn(session.id, "Hello")
    with pytest.raises(ValidationError):
        ctx.sessions.add_agent_turn(session.id, "Hello again")
    with pytest.raises(ValidationError):
        ctx.sessions.add_worker_turn(session.id, "   ")


def test_cannot_end_before_two_answers(make_ctx):
    ctx = make_ctx()
    session = ctx.sessions.start_interview(1)
    talk(ctx, session.id, answers=1)
    with pytest.raises(ValidationError):
        ctx.sessions.end(session.id)
    talk_more = ctx.sessions.add_agent_turn(session.id, "more")
    assert talk_more.index == 2


def test_difficulty_rises_with_good_answers_and_falls_with_poor_ones(make_ctx):
    ctx = make_ctx()
    ctx.roadmap.build(1, DE, L2, "r", "t")
    session = ctx.sessions.start_quest(1, DE)
    assert session.difficulty == 2
    for rating, expected in [(0.95, 3), (0.95, 4), (0.95, 5), (0.95, 5), (0.2, 4)]:
        ctx.sessions.add_agent_turn(session.id, "q")
        ctx.sessions.add_worker_turn(session.id, "a")
        ctx.sessions.record_assessment(session.id, TurnAssessment(rating, rating, rating))
        assert ctx.sessions.adjust_difficulty(session.id) == expected


def test_assessment_must_be_in_range_and_only_for_quests(make_ctx):
    ctx = make_ctx()
    ctx.roadmap.build(1, DE, L2, "r", "t")
    quest = ctx.sessions.start_quest(1, DE)
    ctx.sessions.add_agent_turn(quest.id, "q")
    ctx.sessions.add_worker_turn(quest.id, "a")
    with pytest.raises(ValidationError):
        ctx.sessions.record_assessment(quest.id, TurnAssessment(1.5, 0.5, 0.5))
    interview = ctx.sessions.start_interview(1)
    with pytest.raises(ValidationError):
        ctx.sessions.record_assessment(interview.id, TurnAssessment(0.5, 0.5, 0.5))


def test_passed_quest_completes_roadmap_item_and_counts_progress(make_ctx):
    ctx = make_ctx()
    ctx.roadmap.build(1, DE, L2, "r", "t")
    session = ctx.sessions.start_quest(1, DE)
    for _ in range(2):
        ctx.sessions.add_agent_turn(session.id, "q")
        ctx.sessions.add_worker_turn(session.id, "a")
        ctx.sessions.record_assessment(
            session.id, TurnAssessment(0.9, 0.8, 0.9, weak_areas=("numbers",))
        )
    outcome = ctx.sessions.finalize_quest(session.id)

    assert outcome["passed"] is True
    assert outcome["weak_areas"] == ["numbers"]
    assert ctx.repos.roadmap.get(session.roadmap_item_id).status is RoadmapStatus.DONE
    assert ctx.repos.progress.get(1, DE).quests_completed == 1
    assert ctx.repos.memory.weak_areas(1) == ["numbers"]
    assert ctx.sessions.get(session.id).status is SessionStatus.FINALIZED


def test_failed_quest_stays_on_the_roadmap_and_counts_an_attempt(make_ctx):
    ctx = make_ctx()
    ctx.roadmap.build(1, DE, L2, "r", "t")
    session = ctx.sessions.start_quest(1, DE)
    for _ in range(2):
        ctx.sessions.add_agent_turn(session.id, "q")
        ctx.sessions.add_worker_turn(session.id, "a")
        ctx.sessions.record_assessment(session.id, TurnAssessment(0.3, 0.3, 0.5))
    assert ctx.sessions.finalize_quest(session.id)["passed"] is False
    item = ctx.repos.roadmap.get(session.roadmap_item_id)
    assert (item.status, item.attempts) == (RoadmapStatus.PENDING, 1)


def test_quest_with_too_few_assessments_does_not_pass(make_ctx):
    ctx = make_ctx()
    ctx.roadmap.build(1, DE, L2, "r", "t")
    session = ctx.sessions.start_quest(1, DE)
    talk(ctx, session.id)
    assert ctx.sessions.finalize_quest(session.id)["passed"] is False


# ------------------------------------------------------------------ exams


def test_exam_needs_finished_quests(make_ctx):
    ctx = make_ctx()
    ctx.roadmap.build(1, DE, L2, "r", "t")
    with pytest.raises(ValidationError, match="Not ready"):
        ctx.sessions.start_exam(1, DE, L2)


def test_exam_is_blocked_when_level_is_already_verified(make_ctx):
    ctx = make_ctx()
    ctx.roadmap.build(4, DE, L2, "r", "t")  # Ruwan already holds a level-2 badge
    for item in ctx.repos.roadmap.list(4, DE):
        if item.level == L2:
            ctx.roadmap.complete(item.id)
    with pytest.raises(ValidationError, match="Already verified"):
        ctx.sessions.start_exam(4, DE, L2)


def test_exam_scenario_is_never_one_already_practised(make_ctx):
    ctx = make_ctx()
    ctx.roadmap.build(1, DE, L2, "r", "t")
    quest = ctx.sessions.start_quest(1, DE)
    assert quest.scenario_id == "driver-de-2-temple"
    for item in ctx.repos.roadmap.list(1, DE):
        if item.level == L2:
            ctx.roadmap.complete(item.id)
    exam = ctx.sessions.start_exam(1, DE, L2)
    assert exam.scenario_id is None  # nothing unseen is left: the partner must invent one


def test_late_exam_answer_is_discarded_and_flagged(make_ctx):
    ctx = make_ctx()
    ready_roadmap(ctx)
    exam = ctx.sessions.start_exam(1, DE, L2)
    ctx.sessions.add_agent_turn(exam.id, "Hallo")
    turn = ctx.sessions.add_worker_turn(exam.id, "my long answer", EXAM_TURN_SECONDS + 1)
    assert (turn.text, turn.timed_out) == ("", True)
    ctx.sessions.add_agent_turn(exam.id, "Noch einmal")
    on_time = ctx.sessions.add_worker_turn(exam.id, "quick answer", EXAM_TURN_SECONDS - 1)
    assert (on_time.text, on_time.timed_out) == ("quick answer", False)


def test_only_an_ended_exam_can_be_graded_and_only_once(make_ctx):
    ctx = make_ctx()
    ready_roadmap(ctx)
    exam = ctx.sessions.start_exam(1, DE, L2)
    with pytest.raises(ValidationError):  # still active
        ctx.exams.grade_session(exam.id, GOOD)
    talk(ctx, exam.id)
    ctx.sessions.end(exam.id)

    result = ctx.exams.grade_session(exam.id, GOOD)
    assert result.passed
    assert len(ctx.repos.badges.list_for_worker(1)) == 1
    with pytest.raises(ValidationError):  # already graded
        ctx.exams.grade_session(exam.id, GOOD)
    assert len(ctx.repos.badges.list_for_worker(1)) == 1


def test_a_quest_session_cannot_be_graded_as_an_exam(make_ctx):
    ctx = make_ctx()
    ctx.roadmap.build(1, DE, L2, "r", "t")
    quest = ctx.sessions.start_quest(1, DE)
    talk(ctx, quest.id)
    ctx.sessions.end(quest.id)
    with pytest.raises(ValidationError):
        ctx.exams.grade_session(quest.id, GOOD)
    assert ctx.repos.badges.list_for_worker(1) == []


def test_failed_exam_blocks_retake_until_the_cooldown_passes(make_ctx):
    ctx = make_ctx()
    ready_roadmap(ctx)
    exam = ctx.sessions.start_exam(1, DE, L2)
    talk(ctx, exam.id)
    ctx.sessions.end(exam.id)
    assert not ctx.exams.grade_session(exam.id, BAD).passed
    assert ctx.repos.badges.list_for_worker(1) == []

    with pytest.raises(ValidationError, match="cooldown"):
        ctx.sessions.start_exam(1, DE, L2)
    ctx.clock.today = TODAY + timedelta(days=1)
    retake = ctx.sessions.start_exam(1, DE, L2)
    assert retake.kind is SessionKind.EXAM


def test_second_exam_cannot_start_while_one_is_open(make_ctx):
    ctx = make_ctx()
    ready_roadmap(ctx)
    ctx.sessions.start_exam(1, DE, L2)
    with pytest.raises(ValidationError, match="in progress"):
        ctx.sessions.start_exam(1, DE, L2)
