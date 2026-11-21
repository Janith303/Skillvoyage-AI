"""Local knowledge for tourists and guides, and the retrieval step of RAG.

Retrieval is deliberately simple: keyword overlap over a small, curated file. Only entries a local
guide has verified are returned to customers. Drafts are shown only when the demo setting
SHOW_DRAFT_KNOWLEDGE is switched on, and then the answer says so.
"""

import json
import re
from collections.abc import Sequence
from dataclasses import dataclass
from importlib import resources
from typing import Any, Final

_WORD: Final = re.compile(r"[^\W\d_]+", re.UNICODE)
_STOP: Final = frozenset(
    [
        "a",
        "an",
        "and",
        "are",
        "as",
        "at",
        "be",
        "but",
        "by",
        "can",
        "do",
        "for",
        "from",
        "have",
        "how",
        "i",
        "in",
        "is",
        "it",
        "me",
        "my",
        "of",
        "on",
        "or",
        "our",
        "the",
        "to",
        "we",
        "what",
        "when",
        "where",
        "which",
        "who",
        "with",
        "you",
        "your",
        "about",
        "any",
        "some",
        "show",
        "tell",
        "give",
        "find",
        "want",
        "would",
        "like",
        "need",
        "trip",
        "visit",
        "go",
        "see",
        "near",
    ]
)


def _terms(text: str) -> set[str]:
    return {w.lower() for w in _WORD.findall(text) if w.lower() not in _STOP and len(w) > 1}


@dataclass(frozen=True, slots=True)
class Passage:
    """One retrieved piece of knowledge the assistant may quote."""

    id: str
    title: str
    text: str
    verified: bool


class LocalKnowledge:
    """Routes and etiquette, filtered by verification status."""

    def __init__(
        self, routes: Sequence[dict[str, Any]], etiquette: Sequence[str], include_drafts: bool
    ) -> None:
        self._include_drafts = include_drafts
        self._routes = [dict(r) for r in routes]
        self._etiquette = list(etiquette)

    @classmethod
    def load(cls, include_drafts: bool = False) -> "LocalKnowledge":
        """Read the bundled file. Unverified routes stay hidden unless drafts are enabled."""
        text = (
            resources.files("skillvoyage").joinpath("data/local_knowledge.json").read_text("utf-8")
        )
        data = json.loads(text)
        return cls(data["routes"], data["etiquette"], include_drafts)

    def _visible(self, route: dict[str, Any]) -> bool:
        return bool(route["verified"]) or self._include_drafts

    def routes(self) -> list[dict[str, Any]]:
        """Routes customers may see."""
        return [r for r in self._routes if self._visible(r)]

    def etiquette(self) -> list[str]:
        """Etiquette tips are general courtesy, so they are always visible."""
        return list(self._etiquette)

    def search(self, query: str, limit: int = 3) -> list[Passage]:
        """Return the visible routes that share the most words with the query."""
        wanted = _terms(query)
        if not wanted:
            return []
        scored: list[tuple[int, dict[str, Any]]] = []
        for route in self.routes():
            words = _terms(
                " ".join(
                    [
                        route["title"],
                        route["region"],
                        " ".join(route["stops"]),
                        " ".join(route["best_for"]),
                        route["notes"],
                    ]
                )
            )
            score = len(wanted & words)
            # One shared word is often a coincidence ("weather"), so ask for two when we can.
            if score >= min(2, len(wanted)):
                scored.append((score, route))
        scored.sort(key=lambda pair: pair[0], reverse=True)
        return [
            Passage(
                id=route["id"],
                title=route["title"],
                text=f"Stops: {', '.join(route['stops'])}. {route['notes']}",
                verified=bool(route["verified"]),
            )
            for _, route in scored[:limit]
        ]
