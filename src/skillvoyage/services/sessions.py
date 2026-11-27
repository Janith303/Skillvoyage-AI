"""The session engine: the rules of every conversation between a worker and an agent.

Agents decide what to say and how to judge; this class enforces turn order, time limits,
difficulty changes, exam eligibility and outcomes, so a model cannot break the rules.
"""

import random
from collections.abc import Callable, Sequence
from datetime import UTC, date, datetime, timedelta
from typing import Any, Final

from skillvoyage.domain.learning import (
    Session,
    SessionKind,
    SessionStatus,
    Speaker,
    Turn,
    TurnAssessment,
)
from skillvoyage.domain.models import SpeakingLevel, TargetLanguage
from skillvoyage.errors import ValidationError
from skillvoyage.services.roadmap import RoadmapService
from skillvoyage.services.scenarios import ScenarioLibrary
from skillvoyage.storage.repositories import Repositories

MAX_TURNS: Final[dict[SessionKind, int]] = {
    SessionKind.INTERVIEW: 6,
    SessionKind.PLACEMENT: 3,
    SessionKind.QUEST: 5,
    SessionKind.EXAM: 5,
}
"""Worker answers allowed per session before it must end."""

MIN_TURNS_TO_END: Final[int] = 2
EXAM_TURN_SECONDS: Final[float] = 45.0
EXAM_COOLDOWN_DAYS: Final[int] = 1
QUEST_PASS_AVERAGE: Final[float] = 0.6
MIN_ASSESSED_TURNS: Final[int] = 2
MIN_DIFFICULTY: Final[int] = 1
MAX_DIFFICULTY: Final[int] = 5
_RAISE_AT: Final[float] = 0.8
_LOWER_AT: Final[float] = 0.5
_DEFAULT_DIFFICULTY: Final[int] = 2


def _check_rating(name: str, value: float) -> None:
    if not 0.0 <= value <= 1.0:
        msg = f"{name} must be between 0 and 1, got {value}"
        raise ValidationError(msg)


def _now_utc() -> datetime:
    return datetime.now(UTC)


class SessionService:
    """Creates sessions and applies the rules to every turn and outcome."""

    def __init__(
        self,
        repos: Repositories,
        scenarios: ScenarioLibrary,
        roadmap: RoadmapService,
        clock: Callable[[], date],
        rng: random.Random | None = None,
        timer: Callable[[], datetime] = _now_utc,
    ) -> None:
        self._repos = repos
        self._scenarios = scenarios
        self._roadmap = roadmap
        self._clock = clock
        self._rng = rng or random.Random()
        self._timer = timer

    # ------------------------------------------------------------------ starting

    def start_interview(self, worker_id: int) -> Session:
        """Open the skill-discovery interview."""
        self._repos.workers.get(worker_id)
        return self._repos.sessions.create(
            worker_id=worker_id,
            kind=SessionKind.INTERVIEW,
            difficulty=_DEFAULT_DIFFICULTY,
            max_turns=MAX_TURNS[SessionKind.INTERVIEW],
            started_on=self._clock(),
        )

    def start_placement(self, worker_id: int, language: TargetLanguage) -> Session:
        """Open the spoken placement check in a target language."""
        self._repos.workers.get(worker_id)
        return self._repos.sessions.create(
            worker_id=worker_id,
            kind=SessionKind.PLACEMENT,
            difficulty=_DEFAULT_DIFFICULTY,
            max_turns=MAX_TURNS[SessionKind.PLACEMENT],
            started_on=self._clock(),
            language=language,
        )

    def start_quest(
        self, worker_id: int, language: TargetLanguage, roadmap_item_id: int | None = None
    ) -> Session:
        """Open the next quest on the worker's roadmap.

        Raises:
            ValidationError: If the roadmap has no pending quest.
        """
        worker = self._repos.workers.get(worker_id)
        item = (
            self._repos.roadmap.get(roadmap_item_id)
            if roadmap_item_id is not None
            else self._roadmap.next_item(worker_id, language)
        )
        if item is None:
            msg = "No pending quest. Ask the Coach Planner to build or extend the roadmap."
            raise ValidationError(msg)
        if (
            item.worker_id != worker_id
            or item.language != language
            or item.status.value != "pending"
        ):
            msg = "Choose a pending quest from your own language roadmap."
            raise ValidationError(msg)
        options = self._scenarios.find(worker.job, language, item.level)
        return self._repos.sessions.create(
            worker_id=worker_id,
            kind=SessionKind.QUEST,
            difficulty=int(item.level),
            max_turns=MAX_TURNS[SessionKind.QUEST],
            started_on=self._clock(),
            language=language,
            level=item.level,
            scenario_id=self._rng.choice(options).id if options else None,
            quest_id=item.quest_id,
            roadmap_item_id=item.id,
        )

    def start_exam(self, worker_id: int, language: TargetLanguage, level: SpeakingLevel) -> Session:
        """Open a spoken exam, if the worker is eligible.

        The scenario is one the worker has never met in a quest or exam. If none is left, no
        scenario is attached and the Speaking Partner must invent a fresh situation.

        Raises:
            ValidationError: If quests are unfinished, the level is already verified, an exam
                is in progress, or the retake cooldown has not passed.
        """
        worker = self._repos.workers.get(worker_id)
        today = self._clock()
        reason = self.exam_block_reason(worker_id, language, level)
        if reason:
            raise ValidationError(reason)
        used = self._repos.sessions.used_scenarios(worker_id, language)
        unseen = [s for s in self._scenarios.find(worker.job, language, level) if s.id not in used]
        return self._repos.sessions.create(
            worker_id=worker_id,
            kind=SessionKind.EXAM,
            difficulty=int(level),
            max_turns=MAX_TURNS[SessionKind.EXAM],
            started_on=today,
            language=language,
            level=level,
            scenario_id=self._rng.choice(unseen).id if unseen else None,
        )

    def exam_block_reason(
        self, worker_id: int, language: TargetLanguage, level: SpeakingLevel
    ) -> str | None:
        """Return the same eligibility reason used when opening an exam, without writing state."""
        today = self._clock()
        if not self._roadmap.exam_ready(worker_id, language, level):
            msg = f"Not ready: finish every quest up to level {int(level)} first"
            return msg
        held = self._repos.badges.highest_active_level(worker_id, language, today)
        if held is not None and held >= level:
            msg = f"Already verified at level {int(held)} until the badge expires"
            return msg
        last = self._repos.sessions.latest_exam(worker_id, language, level)
        if last is not None:
            if last.status is not SessionStatus.FINALIZED:
                msg = "An exam for this level is already in progress"
                return msg
            retake_on = last.started_on + timedelta(days=EXAM_COOLDOWN_DAYS)
            if not last.outcome.get("passed") and today < retake_on:
                msg = f"Retake cooldown: try again on {retake_on.isoformat()}"
                return msg
        return None

    # ------------------------------------------------------------------ reading

    def get(self, session_id: int) -> Session:
        """Return a session."""
        return self._repos.sessions.get(session_id)

    def turns(self, session_id: int) -> list[Turn]:
        """Return a session's turns."""
        return self._repos.sessions.turns(session_id)

    def worker_turn_count(self, session_id: int) -> int:
        """Number of answers the worker has given."""
        return sum(1 for t in self.turns(session_id) if t.speaker is Speaker.WORKER)

    def _require(
        self,
        session_id: int,
        *,
        kinds: Sequence[SessionKind] | None = None,
        statuses: Sequence[SessionStatus] = (SessionStatus.ACTIVE,),
    ) -> Session:
        session = self._repos.sessions.get(session_id)
        if kinds is not None and session.kind not in kinds:
            allowed = ", ".join(k.value for k in kinds)
            msg = f"Session {session_id} is a {session.kind.value} session; expected: {allowed}"
            raise ValidationError(msg)
        if session.status not in statuses:
            msg = f"Session {session_id} is {session.status.value}"
            raise ValidationError(msg)
        return session

    # ------------------------------------------------------------------ turns

    def add_agent_turn(
        self,
        session_id: int,
        text: str,
        *,
        english_meaning: str | None = None,
        sinhala_meaning: str | None = None,
        pronunciation: str | None = None,
    ) -> Turn:
        """Record what the agent says. Only allowed when it is the agent's turn."""
        session = self._require(session_id)
        if not text.strip():
            msg = "The agent's line cannot be empty"
            raise ValidationError(msg)
        turns = self.turns(session_id)
        if turns and turns[-1].speaker is Speaker.AGENT:
            msg = "It is the worker's turn to speak; wait for their answer"
            raise ValidationError(msg)
        turn = self._repos.sessions.add_turn(
            session_id,
            Speaker.AGENT,
            text.strip(),
            english_meaning=english_meaning,
            sinhala_meaning=sinhala_meaning,
            pronunciation=pronunciation,
        )
        if session.kind is SessionKind.EXAM:
            self._repos.sessions.set_outcome(
                session_id,
                {**session.outcome, "answer_started_at": self._timer().isoformat()},
            )
        return turn

    def add_worker_turn(
        self, session_id: int, text: str, elapsed_seconds: float | None = None
    ) -> Turn:
        """Record the worker's answer. In exams a late answer is discarded and flagged."""
        session = self._require(session_id)
        turns = self.turns(session_id)
        if not turns or turns[-1].speaker is Speaker.WORKER:
            msg = "It is the agent's turn to speak"
            raise ValidationError(msg)
        started_at = session.outcome.get("answer_started_at")
        if session.kind is SessionKind.EXAM and isinstance(started_at, str):
            server_elapsed = (self._timer() - datetime.fromisoformat(started_at)).total_seconds()
            elapsed_seconds = max(elapsed_seconds or 0, server_elapsed)
        timed_out = (
            session.kind is SessionKind.EXAM
            and elapsed_seconds is not None
            and elapsed_seconds > EXAM_TURN_SECONDS
        )
        if timed_out:
            text = ""
        elif not text.strip():
            msg = "The worker's answer cannot be empty"
            raise ValidationError(msg)
        return self._repos.sessions.add_turn(
            session_id,
            Speaker.WORKER,
            text.strip(),
            timed_out=timed_out,
            elapsed_seconds=elapsed_seconds,
        )

    def record_assessment(self, session_id: int, assessment: TurnAssessment) -> Turn:
        """Attach the Speech Coach's judgement to the worker's latest unassessed answer."""
        session = self._require(session_id, kinds=[SessionKind.QUEST])
        _check_rating("understandable", assessment.understandable)
        _check_rating("correct", assessment.correct)
        _check_rating("polite", assessment.polite)
        target = next(
            (
                t
                for t in reversed(self.turns(session_id))
                if t.speaker is Speaker.WORKER and t.assessment is None
            ),
            None,
        )
        if target is None:
            msg = "There is no unassessed worker answer in this session"
            raise ValidationError(msg)
        self._repos.sessions.set_assessment(session_id, target.index, assessment)
        for tag in assessment.weak_areas:
            self._repos.memory.add_weak_area(session.worker_id, tag, "speech_coach", self._clock())
        return target

    def adjust_difficulty(self, session_id: int) -> int:
        """Raise or lower difficulty by at most one step, based on the latest assessed answer."""
        session = self._repos.sessions.get(session_id)
        assessments = [t.assessment for t in self.turns(session_id) if t.assessment is not None]
        if not assessments:
            return session.difficulty
        latest = assessments[-1].average
        step = 1 if latest >= _RAISE_AT else -1 if latest < _LOWER_AT else 0
        new = max(MIN_DIFFICULTY, min(MAX_DIFFICULTY, session.difficulty + step))
        self._repos.sessions.set_difficulty(session_id, new)
        return new

    def end(self, session_id: int) -> Session:
        """End the conversation (the outcome is recorded separately)."""
        self._require(session_id)
        if self.worker_turn_count(session_id) < MIN_TURNS_TO_END:
            msg = f"At least {MIN_TURNS_TO_END} worker answers are needed before ending"
            raise ValidationError(msg)
        self._repos.sessions.set_status(session_id, SessionStatus.ENDED)
        return self._repos.sessions.get(session_id)

    # ------------------------------------------------------------------ outcomes

    def finalize_quest(self, session_id: int) -> dict[str, Any]:
        """Decide whether a quest was passed and update the roadmap and progress."""
        session = self._require(
            session_id,
            kinds=[SessionKind.QUEST],
            statuses=(SessionStatus.ACTIVE, SessionStatus.ENDED),
        )
        assessments = [t.assessment for t in self.turns(session_id) if t.assessment is not None]
        average = sum(a.average for a in assessments) / len(assessments) if assessments else 0.0
        passed = len(assessments) >= MIN_ASSESSED_TURNS and average >= QUEST_PASS_AVERAGE
        if session.roadmap_item_id is not None:
            if passed:
                self._roadmap.complete(session.roadmap_item_id)
                if session.language is not None:
                    self._repos.progress.add_completed_quests(session.worker_id, session.language)
            else:
                self._roadmap.record_attempt(session.roadmap_item_id)
        outcome: dict[str, Any] = {
            "passed": passed,
            "average": round(average, 2),
            "assessed_turns": len(assessments),
            "weak_areas": sorted({tag for a in assessments for tag in a.weak_areas}),
            "quest_id": session.quest_id,
        }
        self._repos.sessions.set_outcome(session_id, outcome)
        self._repos.sessions.set_status(session_id, SessionStatus.FINALIZED)
        return outcome

    def finalize_interview(
        self, session_id: int, strengths: Sequence[str], goal: str
    ) -> dict[str, Any]:
        """Save the interview's findings. Strengths stay 'self-described'."""
        session = self._require(
            session_id,
            kinds=[SessionKind.INTERVIEW],
            statuses=(SessionStatus.ACTIVE, SessionStatus.ENDED),
        )
        if self.worker_turn_count(session_id) < MIN_TURNS_TO_END:
            msg = f"At least {MIN_TURNS_TO_END} worker answers are needed to finish the interview"
            raise ValidationError(msg)
        self._repos.workers.set_strengths(session.worker_id, strengths)
        outcome: dict[str, Any] = {"strengths": list(strengths), "goal": goal}
        self._repos.sessions.set_outcome(session_id, outcome)
        self._repos.sessions.set_status(session_id, SessionStatus.FINALIZED)
        return outcome

    def finalize_placement(
        self, session_id: int, level: SpeakingLevel, confidence: float, evidence: str
    ) -> dict[str, Any]:
        """Record the level found by the placement check."""
        session = self._require(
            session_id,
            kinds=[SessionKind.PLACEMENT],
            statuses=(SessionStatus.ACTIVE, SessionStatus.ENDED),
        )
        _check_rating("confidence", confidence)
        if self.worker_turn_count(session_id) < MIN_TURNS_TO_END:
            msg = f"At least {MIN_TURNS_TO_END} worker answers are needed to place a level"
            raise ValidationError(msg)
        if session.language is None:
            msg = "Placement session has no language"
            raise ValidationError(msg)
        self._repos.progress.set_placement(session.worker_id, session.language, level)
        outcome: dict[str, Any] = {
            "language": session.language.value,
            "level": int(level),
            "confidence": confidence,
            "evidence": evidence,
        }
        self._repos.sessions.set_outcome(session_id, outcome)
        self._repos.sessions.set_status(session_id, SessionStatus.FINALIZED)
        return outcome
