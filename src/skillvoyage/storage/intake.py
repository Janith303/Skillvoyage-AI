"""Persistence for discovery conversations and their self-described profile facts."""

import json
from dataclasses import asdict

from skillvoyage.domain.intake import (
    IntakeConversation,
    IntakeMessage,
    IntakeProfile,
    PlacementAdvice,
)
from skillvoyage.domain.models import JobType, SpeakingLevel, TargetLanguage
from skillvoyage.errors import NotFoundError
from skillvoyage.storage.database import Database


class IntakeRepository:
    """Store a conversation as one snapshot so failed model calls do not lose answers."""

    def __init__(self, db: Database) -> None:
        self._db = db
        db.execute(
            "CREATE TABLE IF NOT EXISTS worker_intakes (id TEXT PRIMARY KEY, state TEXT NOT NULL)"
        )

    def save(self, conversation: IntakeConversation) -> None:
        """Insert or replace the latest successful state."""
        self._db.execute(
            "INSERT INTO worker_intakes (id, state) VALUES (?, ?) "
            "ON CONFLICT(id) DO UPDATE SET state = excluded.state",
            (conversation.id, json.dumps(asdict(conversation), ensure_ascii=False)),
        )

    def get(self, conversation_id: str) -> IntakeConversation:
        """Read a fresh copy, or raise when the opaque conversation ID is unknown."""
        row = self._db.query_one(
            "SELECT state FROM worker_intakes WHERE id = ?", (conversation_id,)
        )
        if row is None:
            msg = "This conversation could not be found. Start again from the home page."
            raise NotFoundError(msg)
        raw = json.loads(row["state"])
        profile = raw["profile"]
        profile["job"] = JobType(profile["job"]) if profile["job"] else None
        profile["language"] = TargetLanguage(profile["language"]) if profile["language"] else None
        profile["areas"] = tuple(profile["areas"])
        raw["profile"] = IntakeProfile(**profile)
        raw["messages"] = [IntakeMessage(**message) for message in raw["messages"]]
        raw["coach_messages"] = [
            IntakeMessage(**message) for message in raw.get("coach_messages", [])
        ]
        advice = raw["placement"]
        raw["placement"] = (
            PlacementAdvice(
                SpeakingLevel(advice["level"]), advice["confidence"], advice["evidence"]
            )
            if advice
            else None
        )
        return IntakeConversation(**raw)
