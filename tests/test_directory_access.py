"""Portal separation, real guide eligibility, instant approvals and durable reviews."""

from datetime import date, timedelta

import pytest
from fastapi.testclient import TestClient

from skillvoyage.agents import AppContext
from skillvoyage.agents.intake_profiler import GuidedProfileInterpreter
from skillvoyage.domain.models import JobType, SpeakingLevel, SupportLanguage, TargetLanguage
from skillvoyage.errors import LLMError, ValidationError
from skillvoyage.llm.stub import StubLLM
from skillvoyage.services.accounts import AccountService
from skillvoyage.services.bookings import BookingService
from skillvoyage.services.directory import GuideDirectory
from skillvoyage.services.intake import IntakeService
from skillvoyage.storage import Database
from skillvoyage.storage.intake import IntakeRepository
from skillvoyage.storage.seed import remove_demo_data, seed_demo_data
from skillvoyage.web.accounts import COOKIE_NAME
from skillvoyage.web.api import create_api
from tests.http_helpers import TEST_PASSWORD

TODAY = date(2026, 11, 27)
DE = TargetLanguage.GERMAN
HEADERS = {"X-SkillVoyage-Request": "1"}


@pytest.fixture
def platform():
    db = Database(check_same_thread=False)
    ctx = AppContext.create(StubLLM(), db, clock=lambda: TODAY)
    intake = IntakeService(
        IntakeRepository(db),
        ctx.repos,
        ctx.roadmap,
        GuidedProfileInterpreter(),
        ctx.clock,
        live=False,
    )
    yield create_api(ctx, intake), ctx, db
    db.close()


def register(client, role, name):
    response = client.post(
        "/auth/signup",
        json={
            "email": f"{name}@example.test",
            "name": name,
            "role": role,
            "password": TEST_PASSWORD,
        },
    )
    assert response.status_code == 200, response.text
    return response.json()["user"]


def test_portals_reject_other_roles_without_replacing_the_session(platform):
    app, _, _ = platform
    with TestClient(app, headers=HEADERS) as client:
        for role, other in [("tourist", "guide"), ("guide", "tourist")]:
            user = register(client, role, role)
            token = client.cookies.get(COOKIE_NAME)
            rejected = client.post(
                "/auth/login",
                json={
                    "email": user["email"],
                    "password": TEST_PASSWORD,
                    "role": other,
                },
            )
            assert rejected.status_code == 401
            assert client.cookies.get(COOKIE_NAME) == token
            assert (
                client.post(
                    "/auth/login",
                    json={
                        "email": user["email"],
                        "password": TEST_PASSWORD,
                        "role": role,
                    },
                ).status_code
                == 200
            )
            assert (
                client.post(
                    "/admin/auth/login",
                    json={
                        "username": user["email"],
                        "password": TEST_PASSWORD,
                    },
                ).status_code
                == 401
            )
            assert client.get("/admin/accounts").status_code == 403


def test_registration_can_be_approved_before_intake_and_publication_starts_at_two(platform):
    app, ctx, _ = platform
    with TestClient(app, headers=HEADERS) as guide, TestClient(app, headers=HEADERS) as admin:
        user = register(guide, "guide", "learner")
        state = guide.post("/onboarding", json={"prompt": "I need to learn German"}).json()
        assert state["worker_id"] is None
        assert (
            admin.post(
                "/admin/auth/login",
                json={
                    "username": "admin",
                    "password": "admin123",
                },
            ).status_code
            == 200
        )
        payload = {
            "town": "Kandy",
            "job": "driver",
            "language": "de",
            "level": 1,
            "reason": "Existing qualifications checked",
        }
        approved = admin.post(f"/admin/accounts/{user['id']}/activate-guide", json=payload)
        assert approved.status_code == 200, approved.text
        worker_id = approved.json()["worker"]["id"]
        assert guide.get(f"/onboarding/{state['id']}").json()["worker_id"] == worker_id
        assert guide.get("/account").json()["publicly_listed"] is False
        assert guide.get("/workers").json() == []
        assert guide.get("/search?language=de&verified_only=false").json() == []
        assert guide.get(f"/workers/{worker_id}/state").status_code == 404
        payload["level"] = 2
        assert (
            admin.post(f"/admin/accounts/{user['id']}/activate-guide", json=payload).status_code
            == 200
        )
        assert len(ctx.repos.workers.list_all()) == 1
        assert guide.get("/account").json()["publicly_listed"] is True
        assert guide.get("/search?language=de").json()[0]["worker_id"] == worker_id
        assert guide.get("/search?language=ru").json() == []
        assert guide.get(f"/workers/{worker_id}/state").status_code == 200
        pending = guide.get(f"/onboarding/{state['id']}").json()
        resumed = guide.post(
            f"/onboarding/{state['id']}/answers",
            json={
                "text": "I am a tuk-tuk driver for 8 years in Kandy. I know temple routes well. "
                "I have no German knowledge.",
                "revision": pending["revision"],
            },
        )
        assert resumed.status_code == 200, resumed.text
        assert resumed.json()["stage"] == "ready"
        assert resumed.json()["worker_id"] == worker_id
        assert len(ctx.repos.workers.list_all()) == 1
        assert ctx.repos.badges.highest_active_level(worker_id, DE, TODAY) == 2
        assert (
            guide.post(f"/admin/accounts/{user['id']}/activate-guide", json=payload).status_code
            == 403
        )
        assert (
            admin.post(
                f"/admin/guides/{worker_id}/verification",
                json={
                    "language": "de",
                    "level": None,
                    "reason": "Approval withdrawn",
                },
            ).status_code
            == 200
        )
        assert guide.get("/workers").json() == []
        assert guide.get(f"/workers/{worker_id}/state").status_code == 404


def test_bookings_and_reviews_work_without_the_language_coach(platform, monkeypatch):
    app, ctx, db = platform

    attempts = []

    def failed_coach(*args):
        attempts.append(True)
        raise LLMError("Provider unavailable")

    monkeypatch.setattr("skillvoyage.orchestrator.build_coach_planner", failed_coach)
    with TestClient(app, headers=HEADERS) as guide, TestClient(app, headers=HEADERS) as tourist:
        owner = register(guide, "guide", "working-guide")
        worker = ctx.repos.workers.add(
            "Working Guide", JobType.DRIVER, "Kandy", SupportLanguage.ENGLISH
        )
        ctx.repos.accounts.link_worker(owner["id"], worker.id)
        register(tourist, "tourist", "traveller")
        request = {"worker_id": worker.id, "language": "de", "message": "Temple visit"}
        ctx.repos.badges.issue(
            worker.id, DE, SpeakingLevel.WELCOME, 80, TODAY, TODAY + timedelta(days=1)
        )
        assert tourist.post("/bookings", json=request).status_code == 400
        ctx.repos.badges.issue(
            worker.id, DE, SpeakingLevel.HELPER, 85, TODAY, TODAY + timedelta(days=1)
        )
        trip = tourist.post("/bookings", json=request).json()
        assert (
            guide.post(
                f"/bookings/{trip['id']}/respond", json={"worker_id": worker.id, "accept": True}
            ).status_code
            == 200
        )
        assert (
            guide.post(
                f"/bookings/{trip['id']}/complete", json={"worker_id": worker.id}
            ).status_code
            == 200
        )
        feedback = {"booking_id": trip["id"], "rating": 4, "comment": "Helpful local knowledge"}
        assert tourist.post("/reviews", json=feedback).status_code == 200
        assert attempts == [True]
        assert tourist.post("/reviews", json=feedback).status_code == 400
        assert tourist.get(f"/bookings/{trip['id']}").json()["reviewed"] is True
        public = tourist.get(f"/workers/{worker.id}/state").json()
        assert public["reviews"][0]["comment"] == feedback["comment"]
        assert guide.get("/account").json()["reviews"] == public["reviews"]
        result = tourist.get("/search?language=de").json()[0]
        assert result["review_count"] == 1
        assert result["average_rating"] == 4
        assert db.query_one("SELECT booking_id FROM reviews")["booking_id"] == trip["id"]


def test_review_storage_rolls_back_when_the_insert_fails(platform):
    _, ctx, db = platform
    worker = ctx.repos.workers.add("Guide", JobType.GUIDE, "Kandy", SupportLanguage.ENGLISH)
    service = BookingService(ctx.repos, ctx.clock, lambda *_: "saved")
    trip = service.request(worker.id, "Traveller", DE, "Trip")
    service.respond(trip.id, worker.id, True)
    service.complete(trip.id, worker.id)
    with pytest.raises(ValidationError):
        service.review(trip.id, 6, "Invalid rating")
    assert ctx.repos.booking_requests.get(trip.id).reviewed is False
    assert db.query_one("SELECT COUNT(*) AS n FROM reviews")["n"] == 0


def test_directory_requires_a_registered_account_and_active_level_two(platform):
    _, ctx, _ = platform
    seed_demo_data(ctx.repos, TODAY)
    directory = GuideDirectory(ctx.repos, ctx.clock)
    assert not directory.visible(4)
    user = AccountService(ctx.repos.accounts).register(
        "real@example.test", "Real", TEST_PASSWORD, "guide"
    )
    ctx.repos.accounts.link_worker(user.id, 4)
    assert directory.visible(4, DE)
    ctx.repos.accounts.set_access(user.id, enabled=True, listed=False)
    assert not directory.visible(4, DE)


def test_demo_cleanup_retains_registered_profiles_and_is_repeatable(platform):
    _, ctx, db = platform
    seed_demo_data(ctx.repos, TODAY)
    user = AccountService(ctx.repos.accounts).register(
        "kept@example.test", "Nimal", TEST_PASSWORD, "guide"
    )
    ctx.repos.accounts.link_worker(user.id, 1)
    assert remove_demo_data(db) == 5
    assert ctx.repos.workers.get(1).name == "Nimal"
    assert ctx.repos.accounts.get(user.id).worker_id == 1
    assert len(ctx.repos.workers.list_all()) == 1
    assert remove_demo_data(db) == 0
    assert db.query_all("PRAGMA foreign_key_check") == []


def test_fresh_api_database_starts_without_sample_guides(tmp_path, monkeypatch):
    monkeypatch.setenv("SKILLVOYAGE_DB", str(tmp_path / "fresh.db"))
    monkeypatch.setenv("LLM_PROVIDER_ORDER", " ")
    with TestClient(create_api()) as client:
        assert client.get("/workers").json() == []
        assert client.get("/search?language=de&verified_only=false").json() == []
