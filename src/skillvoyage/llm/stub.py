"""Offline stand-in for a language model, so the whole app runs with no API key.

It follows each agent's obvious next step, using only the tools that agent was given. Its words
are canned, so it proves the wiring, not the quality of the language. Real keys in ``.env``
replace it. It deliberately depends on nothing above the ``llm`` layer.
"""

import json
import re
from collections.abc import Sequence
from typing import Any, Final, cast

from skillvoyage.llm.base import ChatMessage, LLMResponse, ToolCall, ToolSpec

_RATING: Final[float] = 0.8
_RUBRIC: Final[tuple[str, ...]] = (
    "comprehensibility",
    "accuracy",
    "politeness",
    "task_completion",
    "fluency",
)
_SESSION_RE: Final = re.compile(r"[Ss]ession (\d+)")
_WORKER_RE: Final = re.compile(r"[Ww]orker (\d+)")
_LANGUAGE_RE: Final = re.compile(r'"language": "(\w+)"')
_LEVEL_RE: Final = re.compile(r'"level": (\d)')
_SPOKEN: Final[dict[str, tuple[str, ...]]] = {
    "interview": (
        "Erzählen Sie mir von Ihrer Arbeit.",
        "Welche Touristen treffen Sie am häufigsten?",
    ),
    "placement": (
        "Guten Tag! Woher kommen Sie?",
        "Können Sie mir den Weg zum Bahnhof erklären?",
    ),
    "quest": (
        "Entschuldigung, wie komme ich zum Zahntempel?",
        "Und wie weit ist das? Was kostet die Fahrt?",
    ),
    "exam": (
        "Guten Tag! Ich habe meinen Hut vergessen. Können Sie helfen?",
        "Danke! Was schulde ich Ihnen?",
    ),
}
_FINAL_TEXT: Final[str] = "(offline stub model) Done."


def _call(name: str, **arguments: Any) -> ToolCall:
    return ToolCall(f"stub-{name}", name, dict(arguments))


def _first_int(pattern: re.Pattern[str], text: str) -> int:
    match = pattern.search(text)
    return int(match.group(1)) if match else 0


def _last_result(messages: Sequence[ChatMessage]) -> dict[str, Any]:
    for message in reversed(messages):
        if message.role == "tool":
            return cast("dict[str, Any]", json.loads(message.content))
    return {}


def _act_on_session(names: set[str], result: dict[str, Any]) -> ToolCall | None:
    """Choose the next action for a session agent, from the session's state."""
    view = result.get("session")
    if not isinstance(view, dict):
        return None
    session_id = int(view["id"])
    kind = str(view["kind"])
    status = str(view["status"])
    answers = int(view["answers_so_far"])

    if "assess_turn" in names:  # the Speech Coach
        if kind == "exam" and status == "ended" and "grade_exam" in names:
            ratings = dict.fromkeys(_RUBRIC, _RATING)
            return _call("grade_exam", session_id=session_id, ratings=ratings)
        if kind == "quest":
            return _call(
                "assess_turn",
                session_id=session_id,
                understandable=_RATING,
                correct=_RATING,
                polite=_RATING,
                feedback="Thanks for practising. This is an example response, "
                "not a language assessment.",
                mistakes=[],
                weak_areas=[],
            )
        return None

    if kind == "interview" and answers >= 2 and "finish_interview" in names:
        return _call(
            "finish_interview",
            session_id=session_id,
            strengths=["storytelling", "local knowledge"],
            goal="Become a guide",
        )
    if kind == "placement" and answers >= 2 and "assess_placement" in names:
        return _call(
            "assess_placement",
            session_id=session_id,
            level=2,
            confidence=0.7,
            evidence="offline stub model",
        )
    if kind in {"quest", "exam"} and answers >= 2 and "end_session" in names:
        return _call("end_session", session_id=session_id, reason="enough answers")
    if "say_to_worker" in names and kind in _SPOKEN:
        lines = _SPOKEN[kind]
        if kind == "quest" and view.get("level") == 1 and view.get("language") == "de":
            lines = (
                "Guten Tag! Wie heißen Sie?",
                "Freut mich! Woher kommen Sie?",
            )
        text = lines[min(answers, len(lines) - 1)]
        return _call("say_to_worker", session_id=session_id, text=text)
    return None


def _plan_after_placement(names: set[str], text: str) -> ToolCall | None:
    """The Coach Planner builds a roadmap once a placement check has finished."""
    if "build_roadmap" not in names or "placement" not in text:
        return None
    worker = _WORKER_RE.search(text)
    language = _LANGUAGE_RE.search(text)
    level = _LEVEL_RE.search(text)
    if worker is None or language is None or level is None:
        return None
    return _call(
        "build_roadmap",
        worker_id=int(worker.group(1)),
        language=language.group(1),
        start_level=int(level.group(1)),
        reason="Placed by the offline stub model.",
    )


def _next_call(names: set[str], messages: Sequence[ChatMessage]) -> ToolCall | None:
    """Pick the next tool call from the conversation so far, or None to finish."""
    made = [c.name for m in messages if m.role == "assistant" for c in m.tool_calls]
    text = "\n".join(m.content for m in messages if m.role == "user")
    if not made:
        if "get_session" in names:
            return _call("get_session", session_id=_first_int(_SESSION_RE, text))
        if "get_worker_state" in names:
            return _call("get_worker_state", worker_id=_first_int(_WORKER_RE, text))
        return None
    if made[-1] == "get_session":
        return _act_on_session(names, _last_result(messages))
    if made[-1] == "get_worker_state":
        return _plan_after_placement(names, text)
    return None


class StubLLM:
    """Follows each agent's obvious next step with canned words. Implements ``LLMClient``."""

    def chat(
        self,
        messages: Sequence[ChatMessage],
        tools: Sequence[ToolSpec] = (),
        *,
        json_mode: bool = False,
        temperature: float | None = None,
    ) -> LLMResponse:
        """Return the next obvious tool call, or a plain final line when nothing is left."""
        call = _next_call({t.name for t in tools}, messages)
        if call is None:
            return LLMResponse(content=_FINAL_TEXT)
        return LLMResponse(tool_calls=(call,))
