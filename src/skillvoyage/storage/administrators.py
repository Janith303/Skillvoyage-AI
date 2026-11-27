"""Console operators, isolated admin sessions and platform-wide reporting."""

import sqlite3
from datetime import date
from typing import Any

from skillvoyage.domain.accounts import Administrator
from skillvoyage.errors import NotFoundError
from skillvoyage.storage.database import Database


class AdministratorRepository:
    """Keep administrators separate from customer/worker account rows."""

    def __init__(self, db: Database) -> None:
        self._db = db

    @staticmethod
    def _operator(row: sqlite3.Row) -> Administrator:
        return Administrator(row["id"], row["username"], bool(row["enabled"]))

    def credentials(self, username: str) -> tuple[Administrator, str] | None:
        """Resolve a console username and its password hash."""
        row = self._db.query_one("SELECT * FROM administrators WHERE username = ?", (username,))
        return (self._operator(row), row["password_hash"]) if row else None

    def configure(self, username: str, password_hash: str) -> Administrator:
        """Synchronize console credentials and revoke previous sessions."""
        with self._db.transaction() as conn:
            conn.execute("DELETE FROM administrator_sessions")
            conn.execute("UPDATE administrators SET enabled = 0 WHERE username != ?", (username,))
            conn.execute(
                "INSERT INTO administrators (username, password_hash, enabled) VALUES (?, ?, 1) "
                "ON CONFLICT(username) DO UPDATE SET "
                "password_hash = excluded.password_hash, enabled = 1",
                (username, password_hash),
            )
        result = self.credentials(username)
        assert result is not None
        return result[0]

    def get(self, admin_id: int) -> Administrator:
        """Read an operator, including disabled historical audit actors."""
        row = self._db.query_one("SELECT * FROM administrators WHERE id = ?", (admin_id,))
        if row is None:
            raise NotFoundError("Administrator not found.")
        return self._operator(row)

    def set_enabled(self, admin_id: int, enabled: bool) -> None:
        """Enable or disable an operator through local administration code."""
        self._db.execute(
            "UPDATE administrators SET enabled = ? WHERE id = ?", (int(enabled), admin_id)
        )
        if not enabled:
            self._db.execute("DELETE FROM administrator_sessions WHERE admin_id = ?", (admin_id,))

    def issue(self, digest: str, admin_id: int, expires: float) -> None:
        """Save only a digest of an opaque admin cookie."""
        self._db.execute(
            "INSERT INTO administrator_sessions (token_hash, admin_id, expires_at) "
            "VALUES (?, ?, ?)",
            (digest, admin_id, expires),
        )

    def current(self, digest: str, now: float) -> Administrator | None:
        """Read a nonexpired console session; normal account sessions are never consulted."""
        row = self._db.query_one(
            "SELECT a.* FROM administrators a JOIN administrator_sessions s ON s.admin_id = a.id "
            "WHERE s.token_hash = ? AND s.expires_at > ? AND a.enabled = 1",
            (digest, now),
        )
        return self._operator(row) if row else None

    def revoke(self, digest: str) -> None:
        """Revoke one console session without affecting tourist or guide login."""
        self._db.execute("DELETE FROM administrator_sessions WHERE token_hash = ?", (digest,))

    def summary(self, today: date) -> dict[str, int]:
        """Read totals across both applications from the shared database."""
        result: dict[str, int] = {}
        for name, query in {
            "accounts": "SELECT COUNT(*) AS n FROM accounts WHERE role IN ('tourist', 'guide')",
            "travellers": "SELECT COUNT(*) AS n FROM accounts WHERE role = 'tourist'",
            "guide_accounts": "SELECT COUNT(*) AS n FROM accounts WHERE role = 'guide'",
            "workers": "SELECT COUNT(*) AS n FROM workers",
            "bookings": "SELECT COUNT(*) AS n FROM booking_requests",
            "pending_bookings": (
                "SELECT COUNT(*) AS n FROM booking_requests WHERE status = 'requested'"
            ),
            "completed_bookings": (
                "SELECT COUNT(*) AS n FROM booking_requests WHERE status = 'completed'"
            ),
            "sessions": "SELECT COUNT(*) AS n FROM sessions",
            "active_sessions": "SELECT COUNT(*) AS n FROM sessions WHERE status = 'active'",
            "exams": "SELECT COUNT(*) AS n FROM sessions WHERE kind = 'exam'",
            "reviews": "SELECT COUNT(*) AS n FROM reviews",
        }.items():
            row = self._db.query_one(query)
            result[name] = int(row["n"]) if row else 0
        verified = self._db.query_one(
            "SELECT COUNT(DISTINCT b.worker_id) AS n FROM badges b "
            "JOIN accounts a ON a.worker_id = b.worker_id "
            "WHERE b.revoked = 0 AND b.level >= 2 AND a.role = 'guide' "
            "AND a.enabled = 1 AND a.listed = 1 AND b.issued_on <= ? AND b.expires_on >= ?",
            (today.isoformat(), today.isoformat()),
        )
        result["verified_guides"] = int(verified["n"]) if verified else 0
        return result

    def reviews(self) -> list[dict[str, Any]]:
        """List review activity with public worker context for console inspection."""
        return [
            dict(row)
            for row in self._db.query_all(
                "SELECT r.*, w.name AS worker_name, w.town FROM reviews r "
                "JOIN workers w ON w.id = r.worker_id ORDER BY r.id DESC LIMIT 500"
            )
        ]
