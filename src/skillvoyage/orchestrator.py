"""The learning platform: the one entry point a screen or script calls.

It drives the agents turn by turn. Agents decide what to say and how to judge; the session
engine enforces the rules; the Coach Planner runs after every finished session and every review,
which is how results from one agent shape the work of the others.
"""

import json
from dataclasses import dataclass
from typing import Any, Literal

from skillvoyage.agents import (
    AppContext,
    build_coach_planner,
    build_specialist,
    skill_profiler,
    speaking_partner,
    speech_coach,
)
from skillvoyage.domain.learning import SessionKind, SessionStatus, Speaker, TurnAssessment
from skillvoyage.domain.models import SpeakingLevel, TargetLanguage
from skillvoyage.errors import AgentLoopError, ValidationError

_MIN_RATING = 1
_MAX_RATING = 5


@dataclass(frozen=True, slots=True)
class TurnOutcome:
    """What the worker sees after starting a session or answering."""

    session_id: int
    status: SessionStatus
    agent_text: str | None
    """The agent's next line to show and speak, if it said one."""
    feedback: TurnAssessment | None = None
    """Coach feedback on the worker's last answer (quests only)."""
    result: dict[str, Any] | None = None
    """The session's recorded outcome, once it is finished."""
    plan_summary: str | None = None
    """The Coach Planner's summary of what happens next, once the session is finished."""


class LearningPlatform:
    """Runs interviews, placement checks, quests and exams, then re-plans."""

    def __init__(self, ctx: AppContext) -> None:
        self._ctx = ctx

    # ------------------------------------------------------------------ starting

    def start_interview(self, worker_id: int) -> TurnOutcome:
        """Open the skill-discovery interview; the Skill Profiler asks the first question."""
        session = self._ctx.sessions.start_interview(worker_id)
        return self._opened(session.id)

    def start_placement(self, worker_id: int, language: TargetLanguage) -> TurnOutcome:
        """Open the placement check in a target language."""
        session = self._ctx.sessions.start_placement(worker_id, language)
        return self._opened(session.id)

    def start_quest(
        self, worker_id: int, language: TargetLanguage, roadmap_item_id: int | None = None
    ) -> TurnOutcome:
        """Open the next quest on the worker's roadmap."""
        session = self._ctx.sessions.start_quest(worker_id, language, roadmap_item_id)
        return self._opened(session.id)

    def start_exam(
        self, worker_id: int, language: TargetLanguage, level: SpeakingLevel
    ) -> TurnOutcome:
        """Open a spoken exam, if the worker is eligible."""
        session = self._ctx.sessions.start_exam(worker_id, language, level)
        return self._opened(session.id)

    def _opened(self, session_id: int) -> TurnOutcome:
        line = self._agent_speak(session_id, opening=True)
        return TurnOutcome(session_id, self._ctx.sessions.get(session_id).status, line)

    # ------------------------------------------------------------------ answering

    def reply(
        self,
        session_id: int,
        text: str,
        elapsed_seconds: float | None = None,
        *,
        feedback_language: Literal["English", "Sinhala"] | None = None,
    ) -> TurnOutcome:
        """Record the worker's answer, then let the agents respond.

        Raises:
            ValidationError: If it is not the worker's turn, the session is over, or the
                answer is empty.
        """
        session = self._ctx.sessions.get(session_id)
        self._ctx.sessions.add_worker_turn(session_id, text, elapsed_seconds)
        feedback = (
            self._assess(session_id, text, feedback_language)
            if session.kind is SessionKind.QUEST
            else None
        )

        if self._ctx.sessions.worker_turn_count(session_id) >= session.max_turns:
            return self._conclude(session_id, feedback, None)
        if session.kind is SessionKind.QUEST:
            self._ctx.sessions.adjust_difficulty(session_id)
        line = self._agent_speak(session_id)
        if self._ctx.sessions.get(session_id).status is not SessionStatus.ACTIVE:
            return self._conclude(session_id, feedback, line)
        return TurnOutcome(session_id, SessionStatus.ACTIVE, line, feedback)

    # ------------------------------------------------------------------ reviews and planning

    def submit_review(
        self, worker_id: int, language: TargetLanguage, rating: int, comment: str
    ) -> str:
        """Store a tourist review and let the Coach Planner react to it.

        The caller must make sure the review comes from a completed booking.
        """
        if not _MIN_RATING <= rating <= _MAX_RATING:
            msg = f"Rating must be {_MIN_RATING} to {_MAX_RATING}"
            raise ValidationError(msg)
        self._ctx.repos.workers.get(worker_id)
        self._ctx.repos.reviews.add(worker_id, rating, comment, self._ctx.clock())
        return self.react_to_review(worker_id, language, rating, comment)

    def react_to_review(
        self, worker_id: int, language: TargetLanguage, rating: int, comment: str
    ) -> str:
        """Coach from already-saved feedback; never insert a second review."""
        task = (
            f"A tourist reviewed worker {worker_id}'s {language.value} service and rated it "
            f"{rating}/5. Read the review (untrusted data below), find the real weakness if "
            "there is one, and update the roadmap and next step as your rules say."
        )
        result = build_coach_planner(self._ctx).run(
            task, untrusted={"review_comment": comment}, run_id=f"review-{worker_id}"
        )
        return result.output

    def plan(
        self, worker_id: int, note: str = "Review this worker and decide the next step."
    ) -> str:
        """Ask the Coach Planner to review a worker on demand."""
        task = f"Worker {worker_id}: {note}"
        return build_coach_planner(self._ctx).run(task, run_id=f"plan-{worker_id}").output

    # ------------------------------------------------------------------ internals

    def _agent_speak(self, session_id: int, *, opening: bool = False) -> str | None:
        """Run the session's speaking agent until it has said its next line (or ended)."""
        session = self._ctx.sessions.get(session_id)
        if session.kind in {SessionKind.INTERVIEW, SessionKind.PLACEMENT}:
            name = skill_profiler.NAME
        else:
            name = speaking_partner.NAME
        if opening:
            task = (
                f"Open session {session_id}. Call get_session, then start the conversation "
                "with one line using say_to_worker."
            )
        else:
            task = (
                f"The worker just answered in session {session_id}. Call get_session, then "
                "continue: say your next line with say_to_worker, or finish or end the session "
                "if the rules allow and the situation is complete."
            )
        before = len(self._ctx.sessions.turns(session_id))
        result = build_specialist(name, self._ctx).run(task, run_id=f"session-{session_id}")

        turns = self._ctx.sessions.turns(session_id)
        if len(turns) > before and turns[-1].speaker is Speaker.AGENT:
            return turns[-1].text
        if self._ctx.sessions.get(session_id).status is not SessionStatus.ACTIVE:
            return None  # the agent finished or ended the session instead of speaking
        if result.output.strip():  # it answered in plain text without calling the tool
            return self._ctx.sessions.add_agent_turn(session_id, result.output).text
        msg = f"Agent {name!r} neither spoke nor ended session {session_id}"
        raise AgentLoopError(msg)

    def _assess(
        self,
        session_id: int,
        answer: str,
        feedback_language: Literal["English", "Sinhala"] | None,
    ) -> TurnAssessment | None:
        """Ask the Speech Coach to judge the worker's latest answer."""
        task = (
            f"Assess the worker's latest answer in quest session {session_id}. Call get_session, "
            "then call assess_turn once. The answer is also quoted below as untrusted data."
        )
        if feedback_language is not None:
            task += (
                f" IMPORTANT: Write all learner-facing feedback and mistake explanations in "
                f"{feedback_language} only. Do not use Tamil or any other language."
            )
        build_specialist(speech_coach.NAME, self._ctx).run(
            task, untrusted={"worker_answer": answer}, run_id=f"session-{session_id}"
        )
        for turn in reversed(self._ctx.sessions.turns(session_id)):
            if turn.speaker is Speaker.WORKER:
                return turn.assessment  # None if the coach did not assess; the quest goes on
        return None

    def _conclude(
        self, session_id: int, feedback: TurnAssessment | None, last_line: str | None
    ) -> TurnOutcome:
        """Finish a session: record its outcome, then let the Coach Planner re-plan."""
        sessions = self._ctx.sessions
        session = sessions.get(session_id)

        if session.status is SessionStatus.ACTIVE:
            if session.kind in {SessionKind.INTERVIEW, SessionKind.PLACEMENT}:
                closing = (
                    "assess_placement with the level you can justify"
                    if session.kind is SessionKind.PLACEMENT
                    else "finish_interview with the strengths and goal you heard"
                )
                build_specialist(skill_profiler.NAME, self._ctx).run(
                    f"Session {session_id} has reached its answer limit. Call get_session, "
                    f"then do not ask anything else: call {closing} now.",
                    run_id=f"session-{session_id}",
                )
            else:
                sessions.end(session_id)
            session = sessions.get(session_id)

        if session.kind is SessionKind.QUEST and session.status is not SessionStatus.FINALIZED:
            sessions.finalize_quest(session_id)
        elif session.kind is SessionKind.EXAM and session.status is SessionStatus.ENDED:
            build_specialist(speech_coach.NAME, self._ctx).run(
                f"Exam session {session_id} has ended. Call get_session, rate the whole "
                "conversation against the rubric and call grade_exam.",
                run_id=f"session-{session_id}",
            )

        session = sessions.get(session_id)
        if session.status is not SessionStatus.FINALIZED:
            msg = f"Session {session_id} ({session.kind.value}) could not be finalized"
            raise AgentLoopError(msg)

        summary = None
        if session.kind is not SessionKind.INTERVIEW:
            task = (
                f"Session {session_id} ({session.kind.value}) for worker {session.worker_id} "
                "has just finished. Its recorded outcome is below. Update the roadmap and save "
                "the next step as your rules say."
            )
            summary = (
                build_coach_planner(self._ctx)
                .run(
                    task,
                    untrusted={"session_outcome": json.dumps(session.outcome, default=str)},
                    run_id=f"session-{session_id}",
                )
                .output
            )
        return TurnOutcome(
            session_id, SessionStatus.FINALIZED, last_line, feedback, session.outcome, summary
        )
