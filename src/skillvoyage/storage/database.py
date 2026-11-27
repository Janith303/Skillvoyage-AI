"""SQLite connection and schema."""

import sqlite3
from collections.abc import Iterator, Sequence
from contextlib import contextmanager
from typing import Any

SCHEMA = """
CREATE TABLE IF NOT EXISTS workers (
    id INTEGER PRIMARY KEY,
    name TEXT NOT NULL,
    job TEXT NOT NULL,
    job_description TEXT,
    town TEXT NOT NULL,
    support_language TEXT NOT NULL,
    strengths TEXT NOT NULL DEFAULT '[]',
    strengths_confirmed INTEGER NOT NULL DEFAULT 0
);

CREATE TABLE IF NOT EXISTS language_progress (
    worker_id INTEGER NOT NULL REFERENCES workers(id),
    language TEXT NOT NULL,
    placement_level INTEGER CHECK (placement_level BETWEEN 1 AND 3),
    verified_level INTEGER CHECK (verified_level BETWEEN 1 AND 3),
    quests_completed INTEGER NOT NULL DEFAULT 0,
    PRIMARY KEY (worker_id, language)
);

CREATE TABLE IF NOT EXISTS badges (
    id INTEGER PRIMARY KEY,
    worker_id INTEGER NOT NULL REFERENCES workers(id),
    language TEXT NOT NULL,
    level INTEGER NOT NULL CHECK (level BETWEEN 1 AND 3),
    score REAL NOT NULL,
    issued_on TEXT NOT NULL,
    expires_on TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS weak_areas (
    id INTEGER PRIMARY KEY,
    worker_id INTEGER NOT NULL REFERENCES workers(id),
    tag TEXT NOT NULL,
    source TEXT NOT NULL,
    created_on TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS next_steps (
    id INTEGER PRIMARY KEY,
    worker_id INTEGER NOT NULL REFERENCES workers(id),
    language TEXT NOT NULL,
    level INTEGER NOT NULL CHECK (level BETWEEN 1 AND 3),
    quest TEXT NOT NULL,
    reason TEXT NOT NULL,
    created_on TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS reviews (
    id INTEGER PRIMARY KEY,
    worker_id INTEGER NOT NULL REFERENCES workers(id),
    rating INTEGER NOT NULL CHECK (rating BETWEEN 1 AND 5),
    comment TEXT NOT NULL DEFAULT '',
    created_on TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS bookings (
    id INTEGER PRIMARY KEY,
    worker_id INTEGER NOT NULL REFERENCES workers(id),
    status TEXT NOT NULL,
    responded_on_time INTEGER NOT NULL CHECK (responded_on_time IN (0, 1))
);

CREATE TABLE IF NOT EXISTS agent_events (
    id INTEGER PRIMARY KEY,
    run_id TEXT NOT NULL,
    agent TEXT NOT NULL,
    kind TEXT NOT NULL,
    payload TEXT NOT NULL,
    created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS roadmap_items (
    id INTEGER PRIMARY KEY,
    worker_id INTEGER NOT NULL REFERENCES workers(id),
    language TEXT NOT NULL,
    level INTEGER NOT NULL CHECK (level BETWEEN 1 AND 3),
    quest_id TEXT NOT NULL,
    position INTEGER NOT NULL,
    status TEXT NOT NULL,
    reason TEXT NOT NULL DEFAULT '',
    added_by TEXT NOT NULL,
    attempts INTEGER NOT NULL DEFAULT 0
);

CREATE TABLE IF NOT EXISTS sessions (
    id INTEGER PRIMARY KEY,
    worker_id INTEGER NOT NULL REFERENCES workers(id),
    kind TEXT NOT NULL,
    language TEXT,
    level INTEGER,
    scenario_id TEXT,
    quest_id TEXT,
    roadmap_item_id INTEGER REFERENCES roadmap_items(id),
    difficulty INTEGER NOT NULL,
    status TEXT NOT NULL,
    max_turns INTEGER NOT NULL,
    started_on TEXT NOT NULL,
    outcome TEXT NOT NULL DEFAULT '{}'
);

CREATE TABLE IF NOT EXISTS turns (
    id INTEGER PRIMARY KEY,
    session_id INTEGER NOT NULL REFERENCES sessions(id),
    idx INTEGER NOT NULL,
    speaker TEXT NOT NULL,
    text TEXT NOT NULL,
    english_meaning TEXT,
    sinhala_meaning TEXT,
    pronunciation TEXT,
    assessment TEXT,
    timed_out INTEGER NOT NULL DEFAULT 0,
    elapsed_seconds REAL,
    UNIQUE (session_id, idx)
);

CREATE TABLE IF NOT EXISTS booking_requests (
    id INTEGER PRIMARY KEY,
    worker_id INTEGER NOT NULL REFERENCES workers(id),
    tourist_name TEXT NOT NULL,
    language TEXT NOT NULL,
    message TEXT NOT NULL,
    status TEXT NOT NULL CHECK (status IN ('requested', 'accepted', 'declined', 'completed')),
    requested_on TEXT NOT NULL,
    decided_on TEXT,
    completed_on TEXT,
    responded_on_time INTEGER,
    reviewed INTEGER NOT NULL DEFAULT 0
);
"""


class Database:
    """A thin wrapper around one SQLite connection.

    Only the ``storage`` package should use this class directly.
    """

    def __init__(self, path: str = ":memory:", *, check_same_thread: bool = True) -> None:
        self._conn = sqlite3.connect(path, check_same_thread=check_same_thread)
        self._conn.row_factory = sqlite3.Row
        self._conn.execute("PRAGMA foreign_keys = ON")
        self._conn.executescript(SCHEMA)
        worker_columns = {
            row["name"] for row in self._conn.execute("PRAGMA table_info(workers)").fetchall()
        }
        if "job_description" not in worker_columns:
            self._conn.execute("ALTER TABLE workers ADD COLUMN job_description TEXT")
            self._conn.commit()
        turn_columns = {
            row["name"] for row in self._conn.execute("PRAGMA table_info(turns)").fetchall()
        }
        for column in ("english_meaning", "sinhala_meaning", "pronunciation"):
            if column not in turn_columns:
                self._conn.execute(f"ALTER TABLE turns ADD COLUMN {column} TEXT")
        self._conn.commit()

    def execute(self, sql: str, params: Sequence[Any] = ()) -> sqlite3.Cursor:
        """Run one write statement and commit it."""
        with self.transaction() as conn:
            return conn.execute(sql, params)

    def query_all(self, sql: str, params: Sequence[Any] = ()) -> list[sqlite3.Row]:
        """Run a read query and return every row."""
        return self._conn.execute(sql, params).fetchall()

    def query_one(self, sql: str, params: Sequence[Any] = ()) -> sqlite3.Row | None:
        """Run a read query and return the first row, or None."""
        row: sqlite3.Row | None = self._conn.execute(sql, params).fetchone()
        return row

    @contextmanager
    def transaction(self) -> Iterator[sqlite3.Connection]:
        """Commit on success, roll back on any error."""
        try:
            yield self._conn
            self._conn.commit()
        except BaseException:
            self._conn.rollback()
            raise

    def close(self) -> None:
        """Close the connection."""
        self._conn.close()
