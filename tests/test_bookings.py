"""Bookings: guides decide, trips complete before review, reviews count once, reliability kept."""

from datetime import date, timedelta

import pytest
from fastapi.testclient import TestClient

from skillvoyage.agents import AppContext
from skillvoyage.agents.intake_profiler import GuidedProfileInterpreter
from skillvoyage.domain.booking import BookingStatus
from skillvoyage.domain.models import TargetLanguage
from skillvoyage.errors import NotFoundError, ValidationError
from skillvoyage.llm.stub import StubLLM
from skillvoyage.services.bookings import BookingService
from skillvoyage.services.intake import IntakeService
from skillvoyage.storage import Database
from skillvoyage.storage.intake import IntakeRepository
from skillvoyage.storage.seed import seed_demo_data
from skillvoyage.web.api import create_api
from tests.http_helpers import login_test_guide, login_test_tourist

TODAY = date(2026, 11, 22)
GUIDE = 4  # Ruwan, a seeded driver in Kandy
OTHER_GUIDE = 1  # Nimal
DE = TargetLanguage.GERMAN


class Clock:
    def __init__(self, day: date) -> None:
        self.day = day

    def __call__(self) -> date:
        return self.day


@pytest.fixture
def world():
    db = Database(check_same_thread=False)
    clock = Clock(TODAY)
    ctx = AppContext.create(StubLLM(), db, clock=clock)
    seed_demo_data(ctx.repos, TODAY)
    intake = IntakeService(
        IntakeRepository(db),
        ctx.repos,
        ctx.roadmap,
        GuidedProfileInterpreter(),
        ctx.clock,
        live=False,
    )
    with TestClient(create_api(ctx, intake)) as client:
        login_test_guide(client, ctx, worker_id=GUIDE)
        login_test_tourist(client, ctx)
        yield client, ctx, clock
    db.close()


def _service(ctx: AppContext) -> BookingService:
    return BookingService(ctx.repos, ctx.clock, lambda *_: "summary")


def test_a_request_needs_a_real_guide_a_name_and_a_message(world):
    _, ctx, _ = world
    service = _service(ctx)
    with pytest.raises(NotFoundError):
        service.request(999, "Anna", DE, "Kandy tour please")
    with pytest.raises(ValidationError):
        service.request(GUIDE, "   ", DE, "Kandy tour please")
    with pytest.raises(ValidationError):
        service.request(GUIDE, "Anna", DE, "")


def test_only_the_guide_can_accept_and_only_once(world):
    _, ctx, _ = world
    service = _service(ctx)
    booking = service.request(GUIDE, "Anna", DE, "Temple tour for two")
    with pytest.raises(ValidationError, match="another guide"):
        service.respond(booking.id, OTHER_GUIDE, accept=True)
    accepted = service.respond(booking.id, GUIDE, accept=True)
    assert accepted.status is BookingStatus.ACCEPTED
    with pytest.raises(ValidationError, match="already"):
        service.respond(booking.id, GUIDE, accept=False)


def test_a_trip_must_be_accepted_and_completed_before_review(world):
    _, ctx, _ = world
    service = _service(ctx)
    booking = service.request(GUIDE, "Anna", DE, "Temple tour for two")
    with pytest.raises(ValidationError, match="accepted"):
        service.complete(booking.id, GUIDE)
    with pytest.raises(ValidationError, match="after the guide marks it complete"):
        service.review(booking.id, 5, "Great")
    service.respond(booking.id, GUIDE, accept=True)
    service.complete(booking.id, GUIDE)
    assert service.review(booking.id, 5, "Great") == "summary"
    with pytest.raises(ValidationError, match="already been reviewed"):
        service.review(booking.id, 1, "Changed my mind")


def test_reviews_reach_the_coach_planner_with_the_guide_and_language(world):
    _, ctx, _ = world
    seen: list[tuple[int, TargetLanguage, int, str]] = []
    service = BookingService(ctx.repos, ctx.clock, lambda *args: seen.append(args) or "planned")
    booking = service.request(GUIDE, "Anna", DE, "Temple tour")
    service.respond(booking.id, GUIDE, accept=True)
    service.complete(booking.id, GUIDE)
    service.review(booking.id, 3, "Directions were unclear.")
    assert seen == [(GUIDE, DE, 3, "Directions were unclear.")]


def test_late_answers_are_not_counted_as_reliable(world):
    _, ctx, clock = world
    service = _service(ctx)
    booking = service.request(GUIDE, "Anna", DE, "Temple tour")
    clock.day = TODAY + timedelta(days=3)
    late = service.respond(booking.id, GUIDE, accept=True)
    assert late.responded_on_time is False


def test_answers_update_the_guides_reliability_in_the_ranking_data(world):
    _, ctx, _ = world
    before = ctx.repos.bookings.reliability_counts(GUIDE)
    service = _service(ctx)
    booking = service.request(GUIDE, "Anna", DE, "Temple tour")
    service.respond(booking.id, GUIDE, accept=True)
    total, on_time = ctx.repos.bookings.reliability_counts(GUIDE)
    assert total == before[0] + 1
    assert on_time == before[1] + 1


def test_the_full_booking_journey_over_http(world):
    client, ctx, _ = world
    created = client.post(
        "/bookings",
        json={
            "worker_id": GUIDE,
            "tourist_name": "Anna",
            "language": "de",
            "message": "Temple tour",
        },
    )
    assert created.status_code == 200
    booking_id = created.json()["id"]
    assert created.json()["status"] == "requested"

    too_early = client.post(
        "/reviews", json={"booking_id": booking_id, "rating": 5, "comment": "Lovely"}
    )
    assert too_early.status_code == 400

    login_test_guide(client, ctx, worker_id=GUIDE)
    inbox = client.get(f"/workers/{GUIDE}/bookings").json()
    assert [b["id"] for b in inbox] == [booking_id]
    accepted = client.post(
        f"/bookings/{booking_id}/respond", json={"worker_id": GUIDE, "accept": True}
    )
    assert accepted.json()["status"] == "accepted"
    done = client.post(f"/bookings/{booking_id}/complete", json={"worker_id": GUIDE})
    assert done.json()["status"] == "completed"

    login_test_tourist(client, ctx)
    reviewed = client.post(
        "/reviews", json={"booking_id": booking_id, "rating": 5, "comment": "Lovely guide"}
    )
    assert reviewed.status_code == 200
    assert isinstance(reviewed.json()["summary"], str)
    assert client.get(f"/bookings/{booking_id}").json()["reviewed"] is True
    again = client.post(
        "/reviews", json={"booking_id": booking_id, "rating": 1, "comment": "Again"}
    )
    assert again.status_code == 400
