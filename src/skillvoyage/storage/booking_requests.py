"""Storage for booking requests. Only this module writes the booking_requests table."""

import sqlite3
from datetime import date

from skillvoyage.domain.booking import BookingRequest, BookingStatus
from skillvoyage.domain.models import TargetLanguage
from skillvoyage.errors import NotFoundError
from skillvoyage.storage.database import Database


class BookingRequestRepository:
    """Create, read and update booking requests."""

    def __init__(self, db: Database) -> None:
        self._db = db

    @staticmethod
    def _from_row(row: sqlite3.Row) -> BookingRequest:
        return BookingRequest(
            id=row["id"],
            worker_id=row["worker_id"],
            tourist_name=row["tourist_name"],
            language=TargetLanguage(row["language"]),
            message=row["message"],
            status=BookingStatus(row["status"]),
            requested_on=date.fromisoformat(row["requested_on"]),
            decided_on=None if row["decided_on"] is None else date.fromisoformat(row["decided_on"]),
            completed_on=(
                None if row["completed_on"] is None else date.fromisoformat(row["completed_on"])
            ),
            responded_on_time=(
                None if row["responded_on_time"] is None else bool(row["responded_on_time"])
            ),
            reviewed=bool(row["reviewed"]),
            tourist_account_id=row["tourist_account_id"],
        )

    def add(
        self,
        worker_id: int,
        tourist_name: str,
        language: TargetLanguage,
        message: str,
        requested_on: date,
        tourist_account_id: int | None = None,
    ) -> BookingRequest:
        """Insert a new request in the ``requested`` state."""
        cursor = self._db.execute(
            "INSERT INTO booking_requests "
            "(worker_id, tourist_name, language, message, status, requested_on, "
            "tourist_account_id) "
            "VALUES (?, ?, ?, ?, ?, ?, ?)",
            (
                worker_id,
                tourist_name,
                language.value,
                message,
                BookingStatus.REQUESTED.value,
                requested_on.isoformat(),
                tourist_account_id,
            ),
        )
        return self.get(int(cursor.lastrowid or 0))

    def get(self, booking_id: int) -> BookingRequest:
        """Return a request or raise ``NotFoundError``."""
        row = self._db.query_one("SELECT * FROM booking_requests WHERE id = ?", (booking_id,))
        if row is None:
            msg = f"Booking {booking_id} not found"
            raise NotFoundError(msg)
        return self._from_row(row)

    def list_for_worker(self, worker_id: int) -> list[BookingRequest]:
        """A guide's requests, newest first."""
        rows = self._db.query_all(
            "SELECT * FROM booking_requests WHERE worker_id = ? ORDER BY id DESC", (worker_id,)
        )
        return [self._from_row(r) for r in rows]

    def list_for_tourist(self, account_id: int) -> list[BookingRequest]:
        """Return only trips owned by this signed-in tourist."""
        return [
            self._from_row(row)
            for row in self._db.query_all(
                "SELECT * FROM booking_requests WHERE tourist_account_id = ? ORDER BY id DESC",
                (account_id,),
            )
        ]

    def list_all(self) -> list[BookingRequest]:
        """List all bookings for the administrator."""
        return [
            self._from_row(row)
            for row in self._db.query_all("SELECT * FROM booking_requests ORDER BY id DESC")
        ]

    def set_status(
        self,
        booking_id: int,
        status: BookingStatus,
        *,
        on: date,
        responded_on_time: bool | None = None,
    ) -> None:
        """Record a decision or completion. The date means decided_on or completed_on."""
        if status is BookingStatus.COMPLETED:
            self._db.execute(
                "UPDATE booking_requests SET status = ?, completed_on = ? WHERE id = ?",
                (status.value, on.isoformat(), booking_id),
            )
            return
        self._db.execute(
            "UPDATE booking_requests SET status = ?, decided_on = ?, responded_on_time = ? "
            "WHERE id = ?",
            (
                status.value,
                on.isoformat(),
                None if responded_on_time is None else int(responded_on_time),
                booking_id,
            ),
        )

    def mark_reviewed(self, booking_id: int) -> None:
        """A completed trip can be reviewed once."""
        self._db.execute("UPDATE booking_requests SET reviewed = 1 WHERE id = ?", (booking_id,))
