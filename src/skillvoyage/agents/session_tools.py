"""Tools shared by the agents that run sessions (interview, placement, quest, exam)."""

from collections.abc import Mapping, Sequence
from dataclasses import asdict
from typing import Any

from skillvoyage.agents.context import AppContext
from skillvoyage.agents.tools import Tool, arg_int, arg_optional_str, arg_str, object_schema
from skillvoyage.domain.learning import Mistake, SessionKind, Speaker
from skillvoyage.errors import ValidationError
from skillvoyage.safety import wrap_untrusted

SESSION_ID_SCHEMA = {"session_id": {"type": "integer"}}


def arg_float(args: Mapping[str, Any], key: str) -> float:
    """Read a required number argument."""
    value = args.get(key)
    if isinstance(value, bool) or not isinstance(value, int | float):
        msg = f"Argument {key!r} must be a number"
        raise ValidationError(msg)
    return float(value)


def arg_mistakes(args: Mapping[str, Any], key: str = "mistakes") -> tuple[Mistake, ...]:
    """Read an optional list of mistake objects."""
    raw = args.get(key) or []
    if not isinstance(raw, list):
        msg = f"Argument {key!r} must be a list of mistake objects"
        raise ValidationError(msg)
    mistakes: list[Mistake] = []
    for item in raw:
        if not isinstance(item, dict):
            msg = f"Each entry in {key!r} must be an object"
            raise ValidationError(msg)
        mistakes.append(
            Mistake(
                wrong=arg_str(item, "wrong"),
                correct=arg_str(item, "correct"),
                explanation=arg_str(item, "explanation"),
                pronunciation=str(item.get("pronunciation") or "").strip(),
            )
        )
    return tuple(mistakes)


def arg_optional_str_list(args: Mapping[str, Any], key: str) -> tuple[str, ...]:
    """Read an optional list of strings."""
    raw = args.get(key) or []
    if not isinstance(raw, list) or not all(isinstance(v, str) for v in raw):
        msg = f"Argument {key!r} must be a list of strings"
        raise ValidationError(msg)
    return tuple(v.strip() for v in raw if v.strip())


def session_view(ctx: AppContext, session_id: int) -> dict[str, Any]:
    """Describe a session for an agent: brief, rules, and the transcript so far.

    Worker lines are wrapped as untrusted data, because they are text from a user.
    """
    session = ctx.sessions.get(session_id)
    worker = ctx.repos.workers.get(session.worker_id)
    quest = ctx.catalogue.get(session.quest_id) if session.quest_id else None
    scenario = ctx.scenarios.get(session.scenario_id) if session.scenario_id else None
    transcript = []
    for turn in ctx.sessions.turns(session_id):
        entry: dict[str, Any] = {"index": turn.index, "speaker": turn.speaker.value}
        if turn.speaker is Speaker.WORKER:
            entry["text"] = wrap_untrusted("worker_said", turn.text) if turn.text else ""
            entry["timed_out"] = turn.timed_out
        else:
            entry["text"] = turn.text
        if turn.assessment is not None:
            entry["assessment"] = asdict(turn.assessment)
        transcript.append(entry)
    answers = ctx.sessions.worker_turn_count(session_id)
    return {
        "session": {
            "id": session.id,
            "kind": session.kind.value,
            "status": session.status.value,
            "language": session.language.value if session.language else None,
            "level": int(session.level) if session.level else None,
            "difficulty": session.difficulty,
            "max_answers": session.max_turns,
            "answers_so_far": answers,
        },
        "worker": {
            "name": worker.name,
            "job": worker.job.value,
            "job_description": (
                wrap_untrusted("worker_job_description", worker.job_description)
                if worker.job_description is not None
                else None
            ),
            "town": worker.town,
            "support_language": worker.support_language.value,
            "strengths": list(worker.strengths),
        },
        "quest": asdict(quest) if quest else None,
        "scenario": asdict(scenario) if scenario else None,
        "invent_new_situation": scenario is None
        and session.kind in {SessionKind.QUEST, SessionKind.EXAM},
        "transcript": transcript,
    }


def get_session_tool(ctx: AppContext) -> Tool:
    """Tool: read a session's brief and transcript."""

    def handler(args: dict[str, Any]) -> dict[str, Any]:
        return session_view(ctx, arg_int(args, "session_id"))

    return Tool(
        "get_session",
        "Read a session: who the worker is, the situation and rules, and everything said so far.",
        object_schema(SESSION_ID_SCHEMA, ["session_id"]),
        handler,
    )


def say_to_worker_tool(ctx: AppContext, kinds: Sequence[SessionKind]) -> Tool:
    """Tool: speak the agent's next line (only in the session kinds this agent may run)."""

    def handler(args: dict[str, Any]) -> dict[str, Any]:
        session_id = arg_int(args, "session_id")
        session = ctx.sessions.get(session_id)
        if session.kind not in kinds:
            allowed = ", ".join(k.value for k in kinds)
            msg = f"You may only speak in {allowed} sessions, not {session.kind.value}"
            raise ValidationError(msg)
        english_meaning = arg_optional_str(args, "english_meaning")
        sinhala_meaning = arg_optional_str(args, "sinhala_meaning")
        pronunciation = arg_optional_str(args, "pronunciation")
        if session.kind is SessionKind.QUEST and (
            not english_meaning or not sinhala_meaning or not pronunciation
        ):
            msg = "Practice quest lines need English and Sinhala meanings and pronunciation."
            raise ValidationError(msg)
        if session.kind is SessionKind.EXAM and (
            english_meaning or sinhala_meaning or pronunciation
        ):
            msg = "Exam lines must not include translations or pronunciation."
            raise ValidationError(msg)
        turn = ctx.sessions.add_agent_turn(
            session_id,
            arg_str(args, "text"),
            english_meaning=english_meaning,
            sinhala_meaning=sinhala_meaning,
            pronunciation=pronunciation,
        )
        return {"said": True, "turn_index": turn.index}

    return Tool(
        "say_to_worker",
        "Say your next line to the worker. For practice quests, also provide its English and "
        "Sinhala meanings and its pronunciation separately; do not include them in the spoken "
        "text. Exams must not include these learning aids.",
        object_schema(
            {
                **SESSION_ID_SCHEMA,
                "text": {"type": "string"},
                "english_meaning": {"type": "string"},
                "sinhala_meaning": {"type": "string"},
                "pronunciation": {"type": "string"},
            },
            ["session_id", "text"],
        ),
        handler,
    )
