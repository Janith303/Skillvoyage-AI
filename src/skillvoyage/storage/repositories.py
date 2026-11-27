"""Repositories: the only code that writes SQL.

Agents and services read and write shared memory through these classes.
"""

import json
import sqlite3
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from datetime import UTC, date, datetime
from typing import Any, Self

from skillvoyage.domain.models import (
    AgentEvent,
    Badge,
    JobType,
    LanguageProgress,
    NextStep,
    Review,
    SpeakingLevel,
    SupportLanguage,
    TargetLanguage,
    Worker,
)
from skillvoyage.errors import NotFoundError, ValidationError
from skillvoyage.storage.accounts import AccountRepository
from skillvoyage.storage.administrators import AdministratorRepository
from skillvoyage.storage.booking_requests import BookingRequestRepository
from skillvoyage.storage.database import Database
from skillvoyage.storage.learning_repositories import RoadmapRepository, SessionRepository


def _level(value: int | None) -> SpeakingLevel | None:
    return None if value is None else SpeakingLevel(value)


class WorkerRepository:
    """Worker profiles."""

    def __init__(self, db: Database) -> None:
        self._db = db

    @staticmethod
    def _from_row(row: sqlite3.Row) -> Worker:
        return Worker(
            id=row["id"],
            name=row["name"],
            job=JobType(row["job"]),
            town=row["town"],
            support_language=SupportLanguage(row["support_language"]),
            strengths=tuple(json.loads(row["strengths"])),
            strengths_confirmed=bool(row["strengths_confirmed"]),
            job_description=row["job_description"],
        )

    def add(
        self,
        name: str,
        job: JobType,
        town: str,
        support_language: SupportLanguage,
        strengths: Sequence[str] = (),
        job_description: str | None = None,
    ) -> Worker:
        """Create a worker and return it."""
        cursor = self._db.execute(
            "INSERT INTO workers (name, job, job_description, town, support_language, strengths) "
            "VALUES (?, ?, ?, ?, ?, ?)",
            (
                name,
                job.value,
                job_description,
                town,
                support_language.value,
                json.dumps(list(strengths)),
            ),
        )
        return self.get(int(cursor.lastrowid or 0))

    def get(self, worker_id: int) -> Worker:
        """Return a worker or raise ``NotFoundError``."""
        row = self._db.query_one("SELECT * FROM workers WHERE id = ?", (worker_id,))
        if row is None:
            msg = f"Worker {worker_id} not found"
            raise NotFoundError(msg)
        return self._from_row(row)

    def list_all(self) -> list[Worker]:
        """Return every worker, in id order."""
        rows = self._db.query_all("SELECT * FROM workers ORDER BY id")
        return [self._from_row(r) for r in rows]

    def set_strengths(self, worker_id: int, strengths: Sequence[str]) -> None:
        """Store self-described strengths (they stay unconfirmed until reviews confirm them)."""
        self.get(worker_id)
        self._db.execute(
            "UPDATE workers SET strengths = ?, strengths_confirmed = 0 WHERE id = ?",
            (json.dumps(list(strengths)), worker_id),
        )

    def update_work(self, worker_id: int, job: JobType, town: str) -> None:
        """Update the service area and work type without replacing learning history."""
        self.get(worker_id)
        self._db.execute(
            "UPDATE workers SET job = ?, town = ? WHERE id = ?", (job.value, town, worker_id)
        )


class ProgressRepository:
    """Per-language learning progress."""

    def __init__(self, db: Database) -> None:
        self._db = db

    @staticmethod
    def _from_row(row: sqlite3.Row) -> LanguageProgress:
        return LanguageProgress(
            worker_id=row["worker_id"],
            language=TargetLanguage(row["language"]),
            placement_level=_level(row["placement_level"]),
            verified_level=_level(row["verified_level"]),
            quests_completed=row["quests_completed"],
        )

    def _ensure(self, worker_id: int, language: TargetLanguage) -> None:
        self._db.execute(
            "INSERT OR IGNORE INTO language_progress (worker_id, language) VALUES (?, ?)",
            (worker_id, language.value),
        )

    def get(self, worker_id: int, language: TargetLanguage) -> LanguageProgress | None:
        """Return progress for one language, or None if the worker never started it."""
        row = self._db.query_one(
            "SELECT * FROM language_progress WHERE worker_id = ? AND language = ?",
            (worker_id, language.value),
        )
        return None if row is None else self._from_row(row)

    def list_for_worker(self, worker_id: int) -> list[LanguageProgress]:
        """Return progress in every language the worker has started."""
        rows = self._db.query_all(
            "SELECT * FROM language_progress WHERE worker_id = ? ORDER BY language",
            (worker_id,),
        )
        return [self._from_row(r) for r in rows]

    def set_placement(self, worker_id: int, language: TargetLanguage, level: SpeakingLevel) -> None:
        """Record the level found by the placement check."""
        self._ensure(worker_id, language)
        self._db.execute(
            "UPDATE language_progress SET placement_level = ? WHERE worker_id = ? AND language = ?",
            (int(level), worker_id, language.value),
        )

    def raise_verified(
        self, worker_id: int, language: TargetLanguage, level: SpeakingLevel
    ) -> None:
        """Record a verified level; it never goes down."""
        self._ensure(worker_id, language)
        self._db.execute(
            "UPDATE language_progress SET verified_level = MAX(COALESCE(verified_level, 0), ?) "
            "WHERE worker_id = ? AND language = ?",
            (int(level), worker_id, language.value),
        )

    def add_completed_quests(
        self, worker_id: int, language: TargetLanguage, count: int = 1
    ) -> None:
        """Increase the completed-quest counter."""
        self._ensure(worker_id, language)
        self._db.execute(
            "UPDATE language_progress SET quests_completed = quests_completed + ? "
            "WHERE worker_id = ? AND language = ?",
            (count, worker_id, language.value),
        )


class BadgeRepository:
    """Exam badges plus auditable administrative verification adjustments."""

    def __init__(self, db: Database) -> None:
        self._db = db

    @staticmethod
    def _from_row(row: sqlite3.Row) -> Badge:
        return Badge(
            id=row["id"],
            worker_id=row["worker_id"],
            language=TargetLanguage(row["language"]),
            level=SpeakingLevel(row["level"]),
            score=row["score"] if row["source"] == "exam" else None,
            issued_on=date.fromisoformat(row["issued_on"]),
            expires_on=date.fromisoformat(row["expires_on"]),
            source=row["source"],
            revoked=bool(row["revoked"]),
        )

    def issue(
        self,
        worker_id: int,
        language: TargetLanguage,
        level: SpeakingLevel,
        score: float,
        issued_on: date,
        expires_on: date,
    ) -> Badge:
        """Insert a badge row and return it."""
        cursor = self._db.execute(
            "INSERT INTO badges (worker_id, language, level, score, issued_on, expires_on) "
            "VALUES (?, ?, ?, ?, ?, ?)",
            (
                worker_id,
                language.value,
                int(level),
                score,
                issued_on.isoformat(),
                expires_on.isoformat(),
            ),
        )
        row = self._db.query_one("SELECT * FROM badges WHERE id = ?", (cursor.lastrowid,))
        assert row is not None
        return self._from_row(row)

    def list_for_worker(self, worker_id: int) -> list[Badge]:
        """Return every badge a worker has earned, newest first."""
        rows = self._db.query_all(
            "SELECT * FROM badges WHERE worker_id = ? ORDER BY issued_on DESC, id DESC",
            (worker_id,),
        )
        return [self._from_row(r) for r in rows]

    def highest_active_level(
        self, worker_id: int, language: TargetLanguage, on: date
    ) -> SpeakingLevel | None:
        """Return the highest unexpired badge level in a language, if any."""
        badge = self.highest_active_badge(worker_id, language, on)
        return badge.level if badge else None

    def highest_active_badge(
        self, worker_id: int, language: TargetLanguage, on: date
    ) -> Badge | None:
        """Read the effective language credential, including its verification source."""
        row = self._db.query_one(
            "SELECT * FROM badges WHERE worker_id = ? AND language = ? "
            "AND revoked = 0 AND issued_on <= ? AND expires_on >= ? "
            "ORDER BY level DESC, issued_on DESC, id DESC LIMIT 1",
            (worker_id, language.value, on.isoformat(), on.isoformat()),
        )
        return self._from_row(row) if row else None

    def worker_ids_with_active_badge(self, language: TargetLanguage, on: date) -> list[int]:
        """Return ids of workers holding an unexpired badge in a language."""
        rows = self._db.query_all(
            "SELECT DISTINCT worker_id FROM badges WHERE language = ? "
            "AND revoked = 0 AND issued_on <= ? AND expires_on >= ? "
            "ORDER BY worker_id",
            (language.value, on.isoformat(), on.isoformat()),
        )
        return [r["worker_id"] for r in rows]

    def admin_adjust(
        self,
        worker_id: int,
        language: TargetLanguage,
        level: SpeakingLevel | None,
        admin_id: int,
        reason: str,
        today: date,
        expires_on: date | None,
    ) -> None:
        """Atomically replace effective verification and retain credentials and an audit record."""
        previous = self.highest_active_level(worker_id, language, today)
        with self._db.transaction() as conn:
            conn.execute(
                "UPDATE badges SET revoked = 1 WHERE worker_id = ? AND language = ?",
                (worker_id, language.value),
            )
            if level is not None and expires_on is not None:
                # Legacy score is required; _from_row exposes admin scores as None.
                conn.execute(
                    "INSERT INTO badges "
                    "(worker_id, language, level, score, issued_on, expires_on, source) "
                    "VALUES (?, ?, ?, 0, ?, ?, 'admin')",
                    (
                        worker_id,
                        language.value,
                        int(level),
                        today.isoformat(),
                        expires_on.isoformat(),
                    ),
                )
            conn.execute(
                "INSERT INTO language_progress (worker_id, language, verified_level) "
                "VALUES (?, ?, ?) ON CONFLICT(worker_id, language) "
                "DO UPDATE SET verified_level = excluded.verified_level",
                (worker_id, language.value, int(level) if level is not None else None),
            )
            conn.execute(
                "INSERT INTO guide_admin_events "
                "(worker_id, language, administrator_id, previous_level, new_level, reason, "
                "created_on, expires_on) VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
                (
                    worker_id,
                    language.value,
                    admin_id,
                    int(previous) if previous else None,
                    int(level) if level is not None else None,
                    reason,
                    today.isoformat(),
                    expires_on.isoformat() if expires_on else None,
                ),
            )

    def admin_history(self, worker_id: int) -> list[dict[str, Any]]:
        """Read recent verification changes with the responsible administrator."""
        return [
            dict(row)
            for row in self._db.query_all(
                "SELECT * FROM ("
                "SELECT e.id, e.worker_id, e.language, e.previous_level, e.new_level, e.reason, "
                "e.created_on, e.expires_on, e.administrator_id, a.username AS admin_name, "
                "1 AS generation FROM guide_admin_events e "
                "JOIN administrators a ON a.id = e.administrator_id WHERE e.worker_id = ? "
                "UNION ALL SELECT -e.id, e.worker_id, e.language, e.previous_level, e.new_level, "
                "e.reason, e.created_on, e.expires_on, NULL, a.name, 0 "
                "FROM guide_verification_events e JOIN accounts a ON a.id = e.admin_account_id "
                "WHERE e.worker_id = ?) "
                "ORDER BY created_on DESC, generation DESC, ABS(id) DESC LIMIT 20",
                (worker_id, worker_id),
            )
        ]


class MemoryRepository:
    """Shared memory the agents read and write: weak areas, decisions, audit events."""

    def __init__(self, db: Database) -> None:
        self._db = db

    def add_weak_area(self, worker_id: int, tag: str, source: str, created_on: date) -> None:
        """Remember something the worker should practise."""
        self._db.execute(
            "INSERT INTO weak_areas (worker_id, tag, source, created_on) VALUES (?, ?, ?, ?)",
            (worker_id, tag, source, created_on.isoformat()),
        )

    def weak_areas(self, worker_id: int) -> list[str]:
        """Return distinct weak-area tags, newest first."""
        rows = self._db.query_all(
            "SELECT tag, MAX(id) AS last_id FROM weak_areas WHERE worker_id = ? "
            "GROUP BY tag ORDER BY last_id DESC",
            (worker_id,),
        )
        return [r["tag"] for r in rows]

    def save_next_step(self, step: NextStep) -> None:
        """Store the Coach Planner's latest decision."""
        self._db.execute(
            "INSERT INTO next_steps (worker_id, language, level, quest, reason, created_on) "
            "VALUES (?, ?, ?, ?, ?, ?)",
            (
                step.worker_id,
                step.language.value,
                int(step.level),
                step.quest,
                step.reason,
                step.created_on.isoformat(),
            ),
        )

    def latest_next_step(self, worker_id: int) -> NextStep | None:
        """Return the most recent decision for a worker, if any."""
        row = self._db.query_one(
            "SELECT * FROM next_steps WHERE worker_id = ? ORDER BY id DESC LIMIT 1",
            (worker_id,),
        )
        if row is None:
            return None
        return NextStep(
            worker_id=row["worker_id"],
            language=TargetLanguage(row["language"]),
            level=SpeakingLevel(row["level"]),
            quest=row["quest"],
            reason=row["reason"],
            created_on=date.fromisoformat(row["created_on"]),
        )

    def record(self, run_id: str, agent: str, kind: str, payload: Mapping[str, Any]) -> None:
        """Append one agent step to the audit trail (implements ``EventLog``)."""
        self._db.execute(
            "INSERT INTO agent_events (run_id, agent, kind, payload, created_at) "
            "VALUES (?, ?, ?, ?, ?)",
            (
                run_id,
                agent,
                kind,
                json.dumps(payload, default=str, ensure_ascii=False),
                datetime.now(UTC).isoformat(timespec="seconds"),
            ),
        )

    def events(self, run_id: str) -> list[AgentEvent]:
        """Return the audit trail of one run in order."""
        rows = self._db.query_all(
            "SELECT * FROM agent_events WHERE run_id = ? ORDER BY id", (run_id,)
        )
        return [
            AgentEvent(
                run_id=r["run_id"],
                agent=r["agent"],
                kind=r["kind"],
                payload=r["payload"],
                created_at=datetime.fromisoformat(r["created_at"]),
            )
            for r in rows
        ]


class ReviewRepository:
    """Tourist reviews (only from completed bookings)."""

    def __init__(self, db: Database) -> None:
        self._db = db

    def add(self, worker_id: int, rating: int, comment: str, created_on: date) -> None:
        """Store a review; the database enforces a rating from 1 to 5."""
        self._db.execute(
            "INSERT INTO reviews (worker_id, rating, comment, created_on) VALUES (?, ?, ?, ?)",
            (worker_id, rating, comment, created_on.isoformat()),
        )

    def add_for_booking(self, booking_id: int, rating: int, comment: str, today: date) -> None:
        """Save feedback and mark the completed trip reviewed in one transaction."""
        with self._db.transaction() as conn:
            booking = conn.execute(
                "SELECT * FROM booking_requests WHERE id = ?", (booking_id,)
            ).fetchone()
            if booking is None or booking["status"] != "completed" or booking["reviewed"]:
                raise ValidationError("This completed trip cannot be reviewed again.")
            conn.execute(
                "INSERT INTO reviews (worker_id, booking_id, rating, comment, created_on) "
                "VALUES (?, ?, ?, ?, ?)",
                (booking["worker_id"], booking_id, rating, comment, today.isoformat()),
            )
            conn.execute("UPDATE booking_requests SET reviewed = 1 WHERE id = ?", (booking_id,))

    def average(self, worker_id: int) -> float | None:
        """Return the real average or no rating when no traveller has reviewed the guide."""
        row = self._db.query_one(
            "SELECT AVG(rating) AS rating FROM reviews WHERE worker_id = ?", (worker_id,)
        )
        return round(float(row["rating"]), 1) if row and row["rating"] is not None else None

    def list_for_worker(self, worker_id: int) -> list[Review]:
        """Return a worker's reviews, newest first."""
        rows = self._db.query_all(
            "SELECT * FROM reviews WHERE worker_id = ? ORDER BY id DESC", (worker_id,)
        )
        return [
            Review(
                id=r["id"],
                worker_id=r["worker_id"],
                rating=r["rating"],
                comment=r["comment"],
                created_on=date.fromisoformat(r["created_on"]),
            )
            for r in rows
        ]


class BookingRepository:
    """Bookings, used here to measure reliability."""

    def __init__(self, db: Database) -> None:
        self._db = db

    def add(self, worker_id: int, status: str, *, responded_on_time: bool) -> None:
        """Record a booking request and whether the worker replied on time."""
        self._db.execute(
            "INSERT INTO bookings (worker_id, status, responded_on_time) VALUES (?, ?, ?)",
            (worker_id, status, int(responded_on_time)),
        )

    def reliability_counts(self, worker_id: int) -> tuple[int, int]:
        """Return ``(total_requests, answered_on_time)``."""
        row = self._db.query_one(
            "SELECT COUNT(*) AS total, COALESCE(SUM(responded_on_time), 0) AS on_time "
            "FROM bookings WHERE worker_id = ?",
            (worker_id,),
        )
        assert row is not None
        return int(row["total"]), int(row["on_time"])


@dataclass(frozen=True, slots=True)
class Repositories:
    """Every repository, bundled so it can be passed around as one dependency."""

    workers: WorkerRepository
    progress: ProgressRepository
    badges: BadgeRepository
    memory: MemoryRepository
    reviews: ReviewRepository
    bookings: BookingRepository
    booking_requests: BookingRequestRepository
    roadmap: RoadmapRepository
    sessions: SessionRepository
    accounts: AccountRepository
    administrators: AdministratorRepository

    @classmethod
    def create(cls, db: Database) -> Self:
        """Build all repositories over one database."""
        return cls(
            workers=WorkerRepository(db),
            progress=ProgressRepository(db),
            badges=BadgeRepository(db),
            memory=MemoryRepository(db),
            reviews=ReviewRepository(db),
            bookings=BookingRepository(db),
            booking_requests=BookingRequestRepository(db),
            roadmap=RoadmapRepository(db),
            sessions=SessionRepository(db),
            accounts=AccountRepository(db),
            administrators=AdministratorRepository(db),
        )
