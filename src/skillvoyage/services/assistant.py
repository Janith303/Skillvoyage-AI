"""The tourist assistant: retrieval first, then (when a live model is on) a grounded answer.

The model is only shown the passages retrieval found, and is told to answer from them. Without a
live model the assistant lists the matching routes itself, so it still works with no key.
"""

from collections.abc import Sequence
from dataclasses import dataclass, field

from skillvoyage.errors import LLMError
from skillvoyage.llm.base import ChatMessage, LLMClient
from skillvoyage.safety import SECURITY_PREAMBLE, wrap_untrusted
from skillvoyage.services.knowledge import LocalKnowledge, Passage

NO_MATCH = (
    "I don't have a checked route for that yet. Try a place such as Kandy, Ella or Galle, "
    "or search for a verified guide."
)
SYSTEM = (
    "You are the travel assistant for a site that books verified local guides in Sri Lanka. "
    "Answer ONLY from the passages you are given. If they do not answer the question, say so and "
    "suggest searching for a guide. Never invent prices, times or availability. Keep it short."
)


@dataclass(frozen=True, slots=True)
class AssistantAnswer:
    """What the assistant says and which routes it based the answer on."""

    reply: str
    route_ids: tuple[str, ...] = ()
    sources: list[str] = field(default_factory=list)


def _passage_block(passages: Sequence[Passage]) -> str:
    return "\n".join(f"[{p.id}] {p.title}: {p.text}" for p in passages)


def answer(
    question: str, knowledge: LocalKnowledge, llm: LLMClient | None, live: bool
) -> AssistantAnswer:
    """Answer one tourist question from verified knowledge only."""
    passages = knowledge.search(question)
    if not passages:
        return AssistantAnswer(NO_MATCH)
    ids = tuple(p.id for p in passages)
    titles = [p.title for p in passages]
    if not live or llm is None:
        reply = "Routes that match your question: " + "; ".join(titles) + "."
        return AssistantAnswer(reply, ids, titles)
    messages = [
        ChatMessage("system", SYSTEM + "\n" + SECURITY_PREAMBLE),
        ChatMessage(
            "user",
            "Passages:\n"
            + _passage_block(passages)
            + "\n\n"
            + wrap_untrusted("tourist_question", question),
        ),
    ]
    try:
        reply = llm.chat(messages).content.strip()
    except LLMError:
        reply = "Routes that match your question: " + "; ".join(titles) + "."
    if not reply:
        reply = "Routes that match your question: " + "; ".join(titles) + "."
    return AssistantAnswer(reply, ids, titles)
