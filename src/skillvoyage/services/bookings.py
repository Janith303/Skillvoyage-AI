"""Booking rules: who may approve, when a trip counts as complete, and when a review is allowed.

The guide always decides; nothing is accepted automatically. A review needs a completed booking,
so reviews cannot be bought or invented. Reliability feeds the ranking through the bookings table.
"""

from collections.abc import Callable
from datetime import date

from skillvoyage.domain.booking import RESPONSE_WINDOW_DAYS, BookingRequest, BookingStatus
from skillvoyage.domain.models import TargetLanguage
from skillvoyage.errors import AgentLoopError, LLMError, ValidationError
from skillvoyage.storage.repositories import Repositories

_MAX_NAME = 60
_MAX_MESSAGE = 500
_MAX_COMMENT = 500

ReviewHook = Callable[[int, TargetLanguage, int, str], str]


class BookingService:
    """Creates requests and applies the approval, completion and review rules."""

    def __init__(
        self, repos: Repositories, clock: Callable[[], date], review_hook: ReviewHook
    ) -> None:
        self._repos = repos
        self._clock = clock
        self._review_hook = review_hook

    def _own(self, booking: BookingRequest, worker_id: int) -> None:
        if booking.worker_id != worker_id:
            msg = "This request is for another guide."
            raise ValidationError(msg)

    def request(
        self,
        worker_id: int,
        tourist_name: str,
        language: TargetLanguage,
        message: str,
        *,
        tourist_account_id: int | None = None,
    ) -> BookingRequest:
        """A tourist asks a guide for a trip.

        Raises:
            NotFoundError: If the guide does not exist.
            ValidationError: If the name or message is empty or too long.
        """
        self._repos.workers.get(worker_id)
        name = tourist_name.strip()
        text = message.strip()
        if not name or len(name) > _MAX_NAME:
            msg = f"Please give your name (up to {_MAX_NAME} characters)."
            raise ValidationError(msg)
        if not text or len(text) > _MAX_MESSAGE:
            msg = f"Please describe your trip (up to {_MAX_MESSAGE} characters)."
            raise ValidationError(msg)
        return self._repos.booking_requests.add(
            worker_id, name, language, text, self._clock(), tourist_account_id
        )

    def get(self, booking_id: int) -> BookingRequest:
        """Read one booking."""
        return self._repos.booking_requests.get(booking_id)

    def for_guide(self, worker_id: int) -> list[BookingRequest]:
        """A guide's inbox."""
        self._repos.workers.get(worker_id)
        return self._repos.booking_requests.list_for_worker(worker_id)

    def respond(self, booking_id: int, worker_id: int, accept: bool) -> BookingRequest:
        """The guide accepts or declines a request. Answers within the window count as reliable.

        Raises:
            ValidationError: If it is another guide's request or it was already answered.
        """
        booking = self._repos.booking_requests.get(booking_id)
        self._own(booking, worker_id)
        if booking.status is not BookingStatus.REQUESTED:
            msg = f"This request is already {booking.status.value}."
            raise ValidationError(msg)
        today = self._clock()
        on_time = (today - booking.requested_on).days <= RESPONSE_WINDOW_DAYS
        status = BookingStatus.ACCEPTED if accept else BookingStatus.DECLINED
        self._repos.booking_requests.set_status(
            booking_id, status, on=today, responded_on_time=on_time
        )
        self._repos.bookings.add(worker_id, status.value, responded_on_time=on_time)
        return self._repos.booking_requests.get(booking_id)

    def complete(self, booking_id: int, worker_id: int) -> BookingRequest:
        """The trip happened. Only an accepted booking can be completed.

        Raises:
            ValidationError: If the booking is not accepted or belongs to another guide.
        """
        booking = self._repos.booking_requests.get(booking_id)
        self._own(booking, worker_id)
        if booking.status is not BookingStatus.ACCEPTED:
            msg = f"Only an accepted trip can be completed; this one is {booking.status.value}."
            raise ValidationError(msg)
        self._repos.booking_requests.set_status(
            booking_id, BookingStatus.COMPLETED, on=self._clock()
        )
        return self._repos.booking_requests.get(booking_id)

    def review(self, booking_id: int, rating: int, comment: str) -> str:
        """Review a completed trip, once. Returns the Coach Planner's summary.

        Raises:
            ValidationError: If the trip is not completed, or was already reviewed.
        """
        booking = self._repos.booking_requests.get(booking_id)
        if booking.status is not BookingStatus.COMPLETED:
            msg = "You can review a trip after the guide marks it complete."
            raise ValidationError(msg)
        if booking.reviewed:
            msg = "This trip has already been reviewed."
            raise ValidationError(msg)
        if not 1 <= rating <= 5:
            raise ValidationError("Choose a rating between 1 and 5.")
        text = comment.strip()[:_MAX_COMMENT]
        self._repos.reviews.add_for_booking(booking_id, rating, text, self._clock())
        try:
            return self._review_hook(booking.worker_id, booking.language, rating, text)
        except (LLMError, AgentLoopError):
            return "Your review is saved. Your guide can see your feedback."
