"""Repositories for the learning loop: roadmaps and sessions."""

import json
import sqlite3
from collections.abc import Mapping
from dataclasses import asdict
from datetime import date
from typing import Any

from skillvoyage.domain.learning import (
    Mistake,
    RoadmapItem,
    RoadmapStatus,
    Session,
    SessionKind,
    SessionStatus,
    Speaker,
    Turn,
    TurnAssessment,
)
from skillvoyage.domain.models import SpeakingLevel, TargetLanguage
from skillvoyage.errors import NotFoundError
from skillvoyage.storage.database import Database


class RoadmapRepository:
    """A worker's personal roadmap: ordered quests per language."""

    def __init__(self, db: Database) -> None:
        self._db = db

    @staticmethod
    def _from_row(row: sqlite3.Row) -> RoadmapItem:
        return RoadmapItem(
            id=row["id"],
            worker_id=row["worker_id"],
            language=TargetLanguage(row["language"]),
            level=SpeakingLevel(row["level"]),
            quest_id=row["quest_id"],
            position=row["position"],
            status=RoadmapStatus(row["status"]),
            reason=row["reason"],
            added_by=row["added_by"],
            attempts=row["attempts"],
        )

    def add(
        self,
        worker_id: int,
        language: TargetLanguage,
        level: SpeakingLevel,
        quest_id: str,
        position: int,
        reason: str,
        added_by: str,
    ) -> RoadmapItem:
        """Insert a pending roadmap item."""
        cursor = self._db.execute(
            "INSERT INTO roadmap_items "
            "(worker_id, language, level, quest_id, position, status, reason, added_by) "
            "VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
            (
                worker_id,
                language.value,
                int(level),
                quest_id,
                position,
                RoadmapStatus.PENDING.value,
                reason,
                added_by,
            ),
        )
        return self.get(int(cursor.lastrowid or 0))

    def get(self, item_id: int) -> RoadmapItem:
        """Return an item or raise ``NotFoundError``."""
        row = self._db.query_one("SELECT * FROM roadmap_items WHERE id = ?", (item_id,))
        if row is None:
            msg = f"Roadmap item {item_id} not found"
            raise NotFoundError(msg)
        return self._from_row(row)

    def list(self, worker_id: int, language: TargetLanguage) -> list[RoadmapItem]:
        """Return every item for a worker and language in roadmap order."""
        rows = self._db.query_all(
            "SELECT * FROM roadmap_items WHERE worker_id = ? AND language = ? "
            "ORDER BY position, id",
            (worker_id, language.value),
        )
        return [self._from_row(r) for r in rows]

    def next_pending(self, worker_id: int, language: TargetLanguage) -> RoadmapItem | None:
        """Return the first pending item, or None."""
        row = self._db.query_one(
            "SELECT * FROM roadmap_items WHERE worker_id = ? AND language = ? AND status = ? "
            "ORDER BY position, id LIMIT 1",
            (worker_id, language.value, RoadmapStatus.PENDING.value),
        )
        return None if row is None else self._from_row(row)

    def position_bounds(self, worker_id: int, language: TargetLanguage) -> tuple[int, int]:
        """Return ``(lowest_pending_position, highest_position)``; zeros when empty."""
        row = self._db.query_one(
            "SELECT "
            "MIN(CASE WHEN status = ? THEN position END) AS low, MAX(position) AS high "
            "FROM roadmap_items WHERE worker_id = ? AND language = ?",
            (RoadmapStatus.PENDING.value, worker_id, language.value),
        )
        if row is None:
            return 0, 0
        return int(row["low"] or 0), int(row["high"] or 0)

    def set_status(self, item_id: int, status: RoadmapStatus) -> None:
        """Change an item's status."""
        self._db.execute(
            "UPDATE roadmap_items SET status = ? WHERE id = ?", (status.value, item_id)
        )

    def add_attempt(self, item_id: int) -> None:
        """Count one more try at a quest."""
        self._db.execute(
            "UPDATE roadmap_items SET attempts = attempts + 1 WHERE id = ?", (item_id,)
        )


def _assessment_to_json(assessment: TurnAssessment) -> str:
    return json.dumps(asdict(assessment), ensure_ascii=False)


def _assessment_from_json(raw: str) -> TurnAssessment:
    data: dict[str, Any] = json.loads(raw)
    return TurnAssessment(
        understandable=data["understandable"],
        correct=data["correct"],
        polite=data["polite"],
        feedback=data.get("feedback", ""),
        mistakes=tuple(Mistake(**m) for m in data.get("mistakes", [])),
        weak_areas=tuple(data.get("weak_areas", [])),
    )


class SessionRepository:
    """Sessions and their turns."""

    def __init__(self, db: Database) -> None:
        self._db = db

    @staticmethod
    def _from_row(row: sqlite3.Row) -> Session:
        return Session(
            id=row["id"],
            worker_id=row["worker_id"],
            kind=SessionKind(row["kind"]),
            difficulty=row["difficulty"],
            status=SessionStatus(row["status"]),
            max_turns=row["max_turns"],
            started_on=date.fromisoformat(row["started_on"]),
            language=None if row["language"] is None else TargetLanguage(row["language"]),
            level=None if row["level"] is None else SpeakingLevel(row["level"]),
            scenario_id=row["scenario_id"],
            quest_id=row["quest_id"],
            roadmap_item_id=row["roadmap_item_id"],
            outcome=json.loads(row["outcome"]),
        )

    def create(
        self,
        *,
        worker_id: int,
        kind: SessionKind,
        difficulty: int,
        max_turns: int,
        started_on: date,
        language: TargetLanguage | None = None,
        level: SpeakingLevel | None = None,
        scenario_id: str | None = None,
        quest_id: str | None = None,
        roadmap_item_id: int | None = None,
    ) -> Session:
        """Insert an active session and return it."""
        cursor = self._db.execute(
            "INSERT INTO sessions (worker_id, kind, language, level, scenario_id, quest_id, "
            "roadmap_item_id, difficulty, status, max_turns, started_on) "
            "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
            (
                worker_id,
                kind.value,
                None if language is None else language.value,
                None if level is None else int(level),
                scenario_id,
                quest_id,
                roadmap_item_id,
                difficulty,
                SessionStatus.ACTIVE.value,
                max_turns,
                started_on.isoformat(),
            ),
        )
        return self.get(int(cursor.lastrowid or 0))

    def get(self, session_id: int) -> Session:
        """Return a session or raise ``NotFoundError``."""
        row = self._db.query_one("SELECT * FROM sessions WHERE id = ?", (session_id,))
        if row is None:
            msg = f"Session {session_id} not found"
            raise NotFoundError(msg)
        return self._from_row(row)

    def list_recent(self) -> list[Session]:
        """Read recent learning activity for the dedicated administration console."""
        return [
            self._from_row(row)
            for row in self._db.query_all("SELECT * FROM sessions ORDER BY id DESC LIMIT 500")
        ]

    def set_status(self, session_id: int, status: SessionStatus) -> None:
        """Change a session's status."""
        self._db.execute("UPDATE sessions SET status = ? WHERE id = ?", (status.value, session_id))

    def set_difficulty(self, session_id: int, difficulty: int) -> None:
        """Store the current difficulty (1-5)."""
        self._db.execute(
            "UPDATE sessions SET difficulty = ? WHERE id = ?", (difficulty, session_id)
        )

    def set_outcome(self, session_id: int, outcome: Mapping[str, Any]) -> None:
        """Store the final outcome as JSON."""
        self._db.execute(
            "UPDATE sessions SET outcome = ? WHERE id = ?",
            (json.dumps(outcome, default=str, ensure_ascii=False), session_id),
        )

    def add_turn(
        self,
        session_id: int,
        speaker: Speaker,
        text: str,
        *,
        timed_out: bool = False,
        elapsed_seconds: float | None = None,
        english_meaning: str | None = None,
        sinhala_meaning: str | None = None,
        pronunciation: str | None = None,
    ) -> Turn:
        """Append a turn; its index is the number of turns before it."""
        row = self._db.query_one(
            "SELECT COUNT(*) AS n FROM turns WHERE session_id = ?", (session_id,)
        )
        index = int(row["n"]) if row else 0
        self._db.execute(
            "INSERT INTO turns (session_id, idx, speaker, text, english_meaning, sinhala_meaning, "
            "pronunciation, timed_out, elapsed_seconds) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
            (
                session_id,
                index,
                speaker.value,
                text,
                english_meaning,
                sinhala_meaning,
                pronunciation,
                int(timed_out),
                elapsed_seconds,
            ),
        )
        return Turn(
            index,
            speaker,
            text,
            None,
            timed_out,
            elapsed_seconds,
            english_meaning,
            sinhala_meaning,
            pronunciation,
        )

    def turns(self, session_id: int) -> list[Turn]:
        """Return a session's turns in order."""
        rows = self._db.query_all(
            "SELECT * FROM turns WHERE session_id = ? ORDER BY idx", (session_id,)
        )
        return [
            Turn(
                index=r["idx"],
                speaker=Speaker(r["speaker"]),
                text=r["text"],
                assessment=None
                if r["assessment"] is None
                else _assessment_from_json(r["assessment"]),
                timed_out=bool(r["timed_out"]),
                elapsed_seconds=r["elapsed_seconds"],
                english_meaning=r["english_meaning"],
                sinhala_meaning=r["sinhala_meaning"],
                pronunciation=r["pronunciation"],
            )
            for r in rows
        ]

    def set_assessment(self, session_id: int, index: int, assessment: TurnAssessment) -> None:
        """Attach an assessment to a turn."""
        self._db.execute(
            "UPDATE turns SET assessment = ? WHERE session_id = ? AND idx = ?",
            (_assessment_to_json(assessment), session_id, index),
        )

    def latest_exam(
        self, worker_id: int, language: TargetLanguage, level: SpeakingLevel
    ) -> Session | None:
        """Return the worker's most recent exam session for a language and level."""
        row = self._db.query_one(
            "SELECT * FROM sessions WHERE worker_id = ? AND kind = ? AND language = ? "
            "AND level = ? ORDER BY id DESC LIMIT 1",
            (worker_id, SessionKind.EXAM.value, language.value, int(level)),
        )
        return None if row is None else self._from_row(row)

    def used_scenarios(self, worker_id: int, language: TargetLanguage) -> set[str]:
        """Return scenario ids the worker has already met in any quest or exam."""
        rows = self._db.query_all(
            "SELECT DISTINCT scenario_id FROM sessions WHERE worker_id = ? "
            "AND language = ? AND scenario_id IS NOT NULL",
            (worker_id, language.value),
        )
        return {r["scenario_id"] for r in rows}

    def recent(self, worker_id: int, limit: int = 5) -> list[Session]:
        """Return a worker's latest sessions, newest first."""
        rows = self._db.query_all(
            "SELECT * FROM sessions WHERE worker_id = ? ORDER BY id DESC LIMIT ?",
            (worker_id, limit),
        )
        return [self._from_row(r) for r in rows]

    def open_for_worker(self, worker_id: int, language: TargetLanguage) -> list[Session]:
        """Find unfinished sessions so selecting a quest can resume instead of duplicating it."""
        rows = self._db.query_all(
            "SELECT * FROM sessions WHERE worker_id = ? AND language = ? "
            "AND status != ? ORDER BY id DESC",
            (worker_id, language.value, SessionStatus.FINALIZED.value),
        )
        return [self._from_row(row) for row in rows]
