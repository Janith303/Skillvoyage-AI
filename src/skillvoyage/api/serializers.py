"""Turn platform objects into the JSON shapes the frontend expects (frontend/src/api/types.ts)."""

import json
from dataclasses import asdict
from typing import Any

from skillvoyage.domain.learning import Session, Speaker, Turn, TurnAssessment
from skillvoyage.domain.models import Badge, RankedWorker, Worker
from skillvoyage.orchestrator import TurnOutcome


def _plain(value: Any) -> Any:
    """Make outcome data JSON-safe (dates and enums become text)."""
    return None if value is None else json.loads(json.dumps(value, default=str))


def worker_json(worker: Worker) -> dict[str, Any]:
    """A worker card: id, name, job and town."""
    return {"id": worker.id, "name": worker.name, "job": worker.job.value, "town": worker.town}


def assessment_json(assessment: TurnAssessment | None) -> dict[str, Any] | None:
    """The Speech Coach's judgement of one answer, or None."""
    if assessment is None:
        return None
    return {
        "understandable": assessment.understandable,
        "correct": assessment.correct,
        "polite": assessment.polite,
        "feedback": assessment.feedback,
        "mistakes": [asdict(m) for m in assessment.mistakes],
        "weak_areas": list(assessment.weak_areas),
    }


def turn_json(turn: Turn) -> dict[str, Any]:
    """One line of a conversation."""
    return {
        "index": turn.index,
        "speaker": "agent" if turn.speaker is Speaker.AGENT else "worker",
        "text": turn.text,
        "timed_out": turn.timed_out,
        "assessment": assessment_json(turn.assessment),
    }


def outcome_json(outcome: TurnOutcome) -> dict[str, Any]:
    """What the worker sees after starting a session or answering."""
    return {
        "session_id": outcome.session_id,
        "status": outcome.status.value,
        "agent_text": outcome.agent_text,
        "feedback": assessment_json(outcome.feedback),
        "result": _plain(outcome.result),
        "plan_summary": outcome.plan_summary,
    }


def session_json(session: Session) -> dict[str, Any]:
    """A session's identity, status and recorded outcome."""
    return {
        "id": session.id,
        "kind": session.kind.value,
        "status": session.status.value,
        "language": session.language.value if session.language else None,
        "level": int(session.level) if session.level is not None else None,
        "outcome": _plain(session.outcome),
    }


def badge_json(badge: Badge) -> dict[str, Any]:
    """A verified badge with its expiry date."""
    return {
        "language": badge.language.value,
        "level": int(badge.level),
        "score": badge.score,
        "expires": badge.expires_on.isoformat(),
    }


def search_json(ranked: RankedWorker) -> dict[str, Any]:
    """A ranked, verified worker for a tourist's search."""
    return {
        "worker_id": ranked.worker.id,
        "name": ranked.worker.name,
        "job": ranked.worker.job.value,
        "town": ranked.worker.town,
        "verified_level": int(ranked.verified_level),
        "score": ranked.score,
        "strengths": list(ranked.worker.strengths),
        "strengths_status": "confirmed" if ranked.worker.strengths_confirmed else "self-described",
    }
