"""Booking requests: a tourist asks a guide, the guide approves, the trip completes, then review."""

from dataclasses import dataclass
from datetime import date
from enum import StrEnum

from skillvoyage.domain.models import TargetLanguage


class BookingStatus(StrEnum):
    """Lifecycle of one booking request. Only a guide can accept or decline."""

    REQUESTED = "requested"
    ACCEPTED = "accepted"
    DECLINED = "declined"
    COMPLETED = "completed"


@dataclass(frozen=True, slots=True)
class BookingRequest:
    """One tourist's request to one guide."""

    id: int
    worker_id: int
    tourist_name: str
    language: TargetLanguage
    message: str
    status: BookingStatus
    requested_on: date
    decided_on: date | None = None
    completed_on: date | None = None
    responded_on_time: bool | None = None
    reviewed: bool = False
    tourist_account_id: int | None = None


RESPONSE_WINDOW_DAYS = 1
"""A guide who answers within this many days counts as reliable (it feeds the ranking)."""
