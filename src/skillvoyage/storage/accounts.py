"""Relational storage for accounts, sessions and ownership of learning conversations."""

import sqlite3

from skillvoyage.domain.accounts import Account, AccountRole
from skillvoyage.errors import NotFoundError, ValidationError
from skillvoyage.storage.database import Database


class AccountRepository:
    """Share identity and ownership across both applications in the existing database."""

    def __init__(self, db: Database) -> None:
        self._db = db

    @staticmethod
    def _account(row: sqlite3.Row) -> Account:
        return Account(
            id=row["id"],
            email=row["email"],
            name=row["name"],
            role=row["role"],
            worker_id=row["worker_id"],
            enabled=bool(row["enabled"]),
            listed=bool(row["listed"]),
            phone=row["phone"],
            country=row["country"],
            bio=row["bio"],
            created_on=row["created_on"],
        )

    def get(self, account_id: int) -> Account:
        """Read an identity without exposing its password hash."""
        row = self._db.query_one(
            "SELECT * FROM accounts WHERE id = ? AND role IN ('tourist', 'guide')", (account_id,)
        )
        if row is None:
            raise NotFoundError("Account not found.")
        return self._account(row)

    def credentials(self, email: str) -> tuple[Account, str] | None:
        """Look up normalized credentials for the authentication service only."""
        row = self._db.query_one(
            "SELECT * FROM accounts WHERE email = ? AND role IN ('tourist', 'guide')", (email,)
        )
        return (self._account(row), row["password_hash"]) if row else None

    def create(self, email: str, name: str, role: AccountRole, password_hash: str) -> Account:
        """Insert a unique account; existing worker identities must be linked by an admin."""
        try:
            cursor = self._db.execute(
                "INSERT INTO accounts (email, name, role, password_hash) VALUES (?, ?, ?, ?)",
                (email, name, role, password_hash),
            )
        except sqlite3.IntegrityError as exc:
            raise ValidationError(
                "An account with this email already exists. Please sign in."
            ) from exc
        return self.get(int(cursor.lastrowid or 0))

    def list_all(self) -> list[Account]:
        """List accounts for an administrator."""
        return [
            self._account(row)
            for row in self._db.query_all(
                "SELECT * FROM accounts WHERE role IN ('tourist', 'guide') ORDER BY id DESC"
            )
        ]

    def profile(self, account_id: int, name: str, phone: str, country: str, bio: str) -> Account:
        """Save profile fields, keeping a linked worker's public name in sync."""
        with self._db.transaction() as conn:
            conn.execute(
                "UPDATE accounts SET name = ?, phone = ?, country = ?, bio = ? WHERE id = ?",
                (name, phone, country, bio, account_id),
            )
            conn.execute(
                "UPDATE workers SET name = ? WHERE id = "
                "(SELECT worker_id FROM accounts WHERE id = ?)",
                (name, account_id),
            )
        return self.get(account_id)

    def link_worker(self, account_id: int, worker_id: int) -> Account:
        """Connect a guide account to exactly one existing worker without replacing another link."""
        account = self.get(account_id)
        if account.role != "guide" or account.worker_id not in (None, worker_id):
            raise ValidationError("Only an unlinked guide account can be linked to this worker.")
        try:
            with self._db.transaction() as conn:
                conn.execute(
                    "UPDATE accounts SET worker_id = ? WHERE id = ?", (worker_id, account_id)
                )
                conn.execute("UPDATE workers SET name = ? WHERE id = ?", (account.name, worker_id))
                conn.execute(
                    "UPDATE worker_intakes SET state = json_set(state, '$.worker_id', ?) "
                    "WHERE id IN (SELECT conversation_id FROM account_intakes "
                    "WHERE account_id = ?) "
                    "AND json_extract(state, '$.worker_id') IS NULL",
                    (worker_id, account_id),
                )
                conn.execute(
                    "INSERT INTO account_intakes (conversation_id, account_id) "
                    "SELECT i.id, ? FROM worker_intakes i "
                    "WHERE json_extract(i.state, '$.worker_id') = ? "
                    "AND NOT EXISTS (SELECT 1 FROM account_intakes WHERE conversation_id = i.id)",
                    (account_id, worker_id),
                )
        except sqlite3.IntegrityError as exc:
            raise ValidationError("This worker is already linked to another account.") from exc
        return self.get(account_id)

    def set_access(self, account_id: int, *, enabled: bool, listed: bool) -> Account:
        """Suspend access or hide a guide listing; academic badges are never changed here."""
        self._db.execute(
            "UPDATE accounts SET enabled = ?, listed = ? WHERE id = ?",
            (int(enabled), int(listed), account_id),
        )
        if not enabled:
            self._db.execute("DELETE FROM account_sessions WHERE account_id = ?", (account_id,))
        return self.get(account_id)

    def delete_empty_registration(self, email: str) -> bool:
        """Remove one unlinked registration only when it owns no saved or booked data."""
        with self._db.transaction() as conn:
            row = conn.execute(
                "SELECT id FROM accounts WHERE email = ? COLLATE NOCASE "
                "AND worker_id IS NULL AND NOT EXISTS "
                "(SELECT 1 FROM account_intakes WHERE account_id = accounts.id) "
                "AND NOT EXISTS "
                "(SELECT 1 FROM booking_requests WHERE tourist_account_id = accounts.id)",
                (email,),
            ).fetchone()
            if row is None:
                return False
            conn.execute("DELETE FROM account_sessions WHERE account_id = ?", (row["id"],))
            conn.execute("DELETE FROM accounts WHERE id = ?", (row["id"],))
            return True

    def public_worker(self, worker_id: int) -> bool:
        """Only an enabled and listed registered guide can have a public profile."""
        row = self._db.query_one(
            "SELECT enabled, listed FROM accounts WHERE worker_id = ? AND role = 'guide'",
            (worker_id,),
        )
        return bool(row and row["enabled"] and row["listed"])

    def public_bio(self, worker_id: int) -> str:
        """Expose only a guide's public biography, never contact or login details."""
        row = self._db.query_one("SELECT bio FROM accounts WHERE worker_id = ?", (worker_id,))
        return str(row["bio"]) if row else ""

    def new_session(self, digest: str, account_id: int, expires_at: float) -> None:
        """Persist only a hash of a high-entropy browser session token."""
        self._db.execute(
            "INSERT INTO account_sessions (token_hash, account_id, expires_at) VALUES (?, ?, ?)",
            (digest, account_id, expires_at),
        )

    def session_account(self, digest: str, now: float) -> Account | None:
        """Resolve a nonexpired session belonging to an active account."""
        row = self._db.query_one(
            "SELECT a.* FROM accounts a JOIN account_sessions s ON s.account_id = a.id "
            "WHERE s.token_hash = ? AND s.expires_at > ? AND a.enabled = 1 "
            "AND a.role IN ('tourist', 'guide')",
            (digest, now),
        )
        return self._account(row) if row else None

    def revoke(self, digest: str) -> None:
        """End one browser session."""
        self._db.execute("DELETE FROM account_sessions WHERE token_hash = ?", (digest,))

    def own_intake(self, account_id: int, conversation_id: str) -> None:
        """Assign a newly created learning conversation to its signed-in guide."""
        self._db.execute(
            "INSERT INTO account_intakes (conversation_id, account_id) VALUES (?, ?)",
            (conversation_id, account_id),
        )

    def intake_owner(self, conversation_id: str) -> int | None:
        """Read the account that owns a learning conversation."""
        row = self._db.query_one(
            "SELECT account_id FROM account_intakes WHERE conversation_id = ?",
            (conversation_id,),
        )
        return int(row["account_id"]) if row else None

    def conversations(self, account_id: int) -> list[str]:
        """Return saved learning conversation IDs, newest first."""
        return [
            str(row["conversation_id"])
            for row in self._db.query_all(
                "SELECT conversation_id FROM account_intakes "
                "WHERE account_id = ? ORDER BY rowid DESC",
                (account_id,),
            )
        ]

    def login_failures(self, key: str, since: float) -> int:
        """Count recent failed attempts for an email and client pair."""
        row = self._db.query_one(
            "SELECT COUNT(*) AS n FROM login_attempts WHERE key = ? AND attempted_at > ?",
            (key, since),
        )
        return int(row["n"]) if row else 0

    def failed_login(self, key: str, now: float) -> None:
        """Record a failed attempt and bound retention to one day."""
        self._db.execute("DELETE FROM login_attempts WHERE attempted_at < ?", (now - 86400,))
        self._db.execute("INSERT INTO login_attempts (key, attempted_at) VALUES (?, ?)", (key, now))
