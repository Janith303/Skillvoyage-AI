"""SQLite connection and schema."""

import sqlite3
from collections.abc import Iterator, Sequence
from contextlib import contextmanager
from typing import Any

SCHEMA = """
CREATE TABLE IF NOT EXISTS administrators (
    id INTEGER PRIMARY KEY,
    username TEXT NOT NULL UNIQUE,
    password_hash TEXT NOT NULL,
    enabled INTEGER NOT NULL DEFAULT 1
);
CREATE TABLE IF NOT EXISTS administrator_sessions (
    token_hash TEXT PRIMARY KEY,
    admin_id INTEGER NOT NULL REFERENCES administrators(id),
    expires_at REAL NOT NULL
);
CREATE TABLE IF NOT EXISTS guide_admin_events (
    id INTEGER PRIMARY KEY,
    worker_id INTEGER NOT NULL REFERENCES workers(id),
    language TEXT NOT NULL,
    administrator_id INTEGER NOT NULL REFERENCES administrators(id),
    previous_level INTEGER,
    new_level INTEGER,
    reason TEXT NOT NULL,
    created_on TEXT NOT NULL,
    expires_on TEXT
);
CREATE TABLE IF NOT EXISTS accounts (
    id INTEGER PRIMARY KEY,
    email TEXT NOT NULL UNIQUE COLLATE NOCASE,
    name TEXT NOT NULL,
    password_hash TEXT NOT NULL,
    role TEXT NOT NULL CHECK (role IN ('tourist', 'guide', 'admin')),
    worker_id INTEGER UNIQUE REFERENCES workers(id),
    enabled INTEGER NOT NULL DEFAULT 1,
    listed INTEGER NOT NULL DEFAULT 1,
    phone TEXT NOT NULL DEFAULT '',
    country TEXT NOT NULL DEFAULT '',
    bio TEXT NOT NULL DEFAULT '',
    created_on TEXT NOT NULL DEFAULT (date('now'))
);
CREATE TABLE IF NOT EXISTS account_sessions (
    token_hash TEXT PRIMARY KEY,
    account_id INTEGER NOT NULL REFERENCES accounts(id) ON DELETE CASCADE,
    expires_at REAL NOT NULL
);
CREATE TABLE IF NOT EXISTS worker_intakes (id TEXT PRIMARY KEY, state TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS account_intakes (
    conversation_id TEXT PRIMARY KEY REFERENCES worker_intakes(id),
    account_id INTEGER NOT NULL REFERENCES accounts(id)
);
CREATE TABLE IF NOT EXISTS login_attempts (key TEXT NOT NULL, attempted_at REAL NOT NULL);
CREATE INDEX IF NOT EXISTS account_intakes_owner ON account_intakes(account_id);
CREATE INDEX IF NOT EXISTS login_attempts_key ON login_attempts(key, attempted_at);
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
    expires_on TEXT NOT NULL,
    source TEXT NOT NULL DEFAULT 'exam' CHECK (source IN ('exam', 'admin')),
    revoked INTEGER NOT NULL DEFAULT 0
);

CREATE TABLE IF NOT EXISTS guide_verification_events (
    id INTEGER PRIMARY KEY,
    worker_id INTEGER NOT NULL REFERENCES workers(id),
    language TEXT NOT NULL,
    admin_account_id INTEGER NOT NULL REFERENCES accounts(id),
    previous_level INTEGER,
    new_level INTEGER,
    reason TEXT NOT NULL,
    created_on TEXT NOT NULL,
    expires_on TEXT
);
CREATE INDEX IF NOT EXISTS verification_history_worker ON guide_verification_events(worker_id, id);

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
    booking_id INTEGER UNIQUE REFERENCES booking_requests(id),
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
    tourist_account_id INTEGER REFERENCES accounts(id),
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
        # Preserve old audit actors, but retire their customer-account sign-in permanently.
        self._conn.execute("UPDATE accounts SET enabled = 0 WHERE role = 'admin'")
        self._conn.execute(
            "DELETE FROM account_sessions WHERE account_id IN "
            "(SELECT id FROM accounts WHERE role = 'admin')"
        )
        badge_columns = {row["name"] for row in self._conn.execute("PRAGMA table_info(badges)")}
        if "source" not in badge_columns:
            self._conn.execute("ALTER TABLE badges ADD COLUMN source TEXT NOT NULL DEFAULT 'exam'")
        if "revoked" not in badge_columns:
            self._conn.execute("ALTER TABLE badges ADD COLUMN revoked INTEGER NOT NULL DEFAULT 0")
        booking_columns = {
            row["name"] for row in self._conn.execute("PRAGMA table_info(booking_requests)")
        }
        if "tourist_account_id" not in booking_columns:
            self._conn.execute(
                "ALTER TABLE booking_requests ADD COLUMN "
                "tourist_account_id INTEGER REFERENCES accounts(id)"
            )
        review_columns = {row["name"] for row in self._conn.execute("PRAGMA table_info(reviews)")}
        if "booking_id" not in review_columns:
            self._conn.execute(
                "ALTER TABLE reviews ADD COLUMN booking_id INTEGER REFERENCES booking_requests(id)"
            )
        self._conn.execute(
            "CREATE UNIQUE INDEX IF NOT EXISTS review_booking ON reviews(booking_id)"
        )
        self._conn.execute(
            "CREATE INDEX IF NOT EXISTS booking_tourist ON booking_requests(tourist_account_id)"
        )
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
