"""Cross-site identities, private bookings, guide ownership and administrator controls."""

import sqlite3
from datetime import date, timedelta

import pytest
from fastapi.testclient import TestClient

from skillvoyage.agents import AppContext
from skillvoyage.agents.intake_profiler import GuidedProfileInterpreter
from skillvoyage.domain.models import SpeakingLevel, TargetLanguage
from skillvoyage.errors import AuthenticationError, AuthorizationError, ValidationError
from skillvoyage.llm.stub import StubLLM
from skillvoyage.services.accounts import SESSION_SECONDS, AccountService
from skillvoyage.services.guide_admin import GuideAdministration
from skillvoyage.services.intake import IntakeService
from skillvoyage.services.journey import JourneyService
from skillvoyage.storage import Database
from skillvoyage.storage.database import SCHEMA
from skillvoyage.storage.intake import IntakeRepository
from skillvoyage.storage.seed import seed_demo_data
from skillvoyage.web.accounts import ADMIN_COOKIE_NAME, COOKIE_NAME
from skillvoyage.web.api import create_api
from tests.http_helpers import TEST_PASSWORD

TODAY = date(2026, 11, 27)
HEADERS = {"X-SkillVoyage-Request": "1"}


@pytest.fixture
def world():
    db = Database(check_same_thread=False)
    ctx = AppContext.create(StubLLM(), db, clock=lambda: TODAY)
    seed_demo_data(ctx.repos, TODAY)
    intake = IntakeService(
        IntakeRepository(db),
        ctx.repos,
        ctx.roadmap,
        GuidedProfileInterpreter(),
        ctx.clock,
        live=False,
    )
    app = create_api(ctx, intake)
    yield app, ctx, db
    db.close()


def signup(client, email, role="tourist", name="Test Traveller"):
    client.headers.update(HEADERS)
    response = client.post(
        "/auth/signup",
        json={
            "email": email,
            "name": name,
            "password": TEST_PASSWORD,
            "role": role,
        },
    )
    assert response.status_code == 200, response.text
    return response.json()["user"]


def admin(client, ctx):
    client.headers.update(HEADERS)
    response = client.post("/admin/auth/login", json={"username": "admin", "password": "admin123"})
    assert response.status_code == 200, response.text
    return ctx.repos.administrators.credentials("admin")[0]


def test_anonymous_visitors_can_browse_but_cannot_read_private_data(world):
    app, _, _ = world
    with TestClient(app, headers=HEADERS) as client:
        assert client.get("/search?language=de").status_code == 200
        assert client.get("/workers/4/state").status_code == 404
        for path in (
            "/account",
            "/account/bookings",
            "/admin/accounts",
            "/bookings/1",
            "/workers/4/bookings",
            "/sessions/1",
            "/onboarding/unknown",
        ):
            assert client.get(path).status_code == 401, path
        assert client.post("/onboarding", json={"prompt": "driver"}).status_code == 401


def test_signup_hashes_credentials_and_blocks_admin_signup(world):
    app, ctx, db = world
    with TestClient(app) as client:
        user = signup(client, " Traveller@Example.Test ")
        assert user["email"] == "traveller@example.test"
        assert "password" not in str(user)
        cookie = client.cookies.get(COOKIE_NAME)
        assert cookie
        assert (
            "HttpOnly"
            in client.post(
                "/auth/login",
                json={"email": user["email"], "password": TEST_PASSWORD, "role": user["role"]},
            ).headers["set-cookie"]
        )
        stored = ctx.repos.accounts.credentials(user["email"])
        assert stored
        assert stored[1] != TEST_PASSWORD
        assert stored[1].startswith("pbkdf2_sha256$")
        session = db.query_one("SELECT token_hash FROM account_sessions LIMIT 1")
        assert session
        assert session["token_hash"] != cookie
        duplicate = client.post(
            "/auth/signup",
            json={
                "email": user["email"],
                "name": "Again",
                "password": TEST_PASSWORD,
            },
        )
        assert duplicate.status_code == 400
        assert (
            client.post(
                "/auth/signup",
                json={
                    "email": "owner@example.test",
                    "name": "Owner",
                    "password": TEST_PASSWORD,
                    "role": "admin",
                    "worker_id": 4,
                },
            ).status_code
            == 422
        )


def test_cookie_session_is_shared_and_logout_revokes_it(world):
    app, _, _ = world
    with TestClient(app) as first, TestClient(app) as second:
        user = signup(first, "traveller@example.test")
        token = first.cookies.get(COOKIE_NAME)
        second.cookies.set(COOKIE_NAME, token)
        assert second.get("/account").json()["user"]["id"] == user["id"]
        assert first.post("/auth/logout").status_code == 200
        assert second.get("/account").status_code == 401


def test_bookings_are_private_to_their_tourist_and_assigned_guide(world):
    app, ctx, _ = world
    with (
        TestClient(app) as tourist,
        TestClient(app) as other,
        TestClient(app) as guide,
        TestClient(app) as owner,
    ):
        traveller = signup(tourist, "anna@example.test", name="Anna")
        signup(other, "other@example.test")
        guide_user = signup(guide, "guide@example.test", "guide", "Ruwan")
        admin(owner, ctx)
        assert (
            other.post(
                f"/admin/accounts/{guide_user['id']}/worker", json={"worker_id": 4}
            ).status_code
            == 403
        )
        assert (
            owner.post(
                f"/admin/accounts/{guide_user['id']}/worker", json={"worker_id": 4}
            ).status_code
            == 200
        )
        response = tourist.post(
            "/bookings",
            json={
                "worker_id": 4,
                "tourist_name": "Forged name",
                "language": "de",
                "message": "A Kandy tour",
                "tourist_account_id": 999,
            },
        )
        assert response.status_code == 200, response.text
        trip = response.json()
        assert trip["tourist_name"] == "Anna"
        stored = ctx.repos.booking_requests.get(trip["id"])
        assert stored.tourist_account_id == traveller["id"]
        assert len(tourist.get("/account/bookings").json()) == 1
        assert other.get("/account/bookings").json() == []
        assert other.get(f"/bookings/{trip['id']}").status_code == 403
        assert other.get(f"/bookings/+{trip['id']}").status_code == 403
        assert other.get("/workers/4/bookings").status_code == 403
        assert len(guide.get("/account/bookings").json()) == 1
        assert (
            tourist.post(
                f"/bookings/{trip['id']}/respond", json={"worker_id": 4, "accept": True}
            ).status_code
            == 403
        )
        assert (
            guide.post(
                f"/bookings/{trip['id']}/respond", json={"worker_id": 1, "accept": True}
            ).status_code
            == 403
        )
        assert (
            guide.post(
                f"/bookings/{trip['id']}/respond", json={"worker_id": 4, "accept": True}
            ).status_code
            == 200
        )
        assert (
            guide.post(f"/bookings/{trip['id']}/complete", json={"worker_id": 4}).status_code == 200
        )
        assert (
            other.post("/reviews", json={"booking_id": trip["id"], "rating": 5}).status_code == 403
        )
        assert (
            tourist.post("/reviews", json={"booking_id": trip["id"], "rating": 5}).status_code
            == 200
        )
        assert len(owner.get("/admin/bookings").json()) == 1


def test_guide_learning_links_to_one_identity_and_keeps_ownership(world):
    app, ctx, _ = world
    with TestClient(app) as guide, TestClient(app) as other:
        user = signup(guide, "driver@example.test", "guide", "Kandy Driver")
        signup(other, "other-guide@example.test", "guide")
        prompt = {
            "prompt": "I am a tuk-tuk driver for 8 years in Kandy. "
            "I know the temple routes well. I have no German knowledge."
        }
        state = guide.post("/onboarding", json=prompt).json()
        assert state["stage"] == "ready"
        profile = guide.get("/account").json()
        assert profile["user"]["worker_id"] == state["worker_id"]
        assert profile["worker"]["name"] == user["name"]
        assert profile["verification"] == "in_training"
        assert other.get(f"/onboarding/{state['id']}").status_code == 403
        assert (
            other.post(
                "/sessions", json={"worker_id": state["worker_id"], "language": "de"}
            ).status_code
            == 403
        )
        session = guide.post(
            "/sessions", json={"worker_id": state["worker_id"], "language": "de"}
        ).json()
        assert other.get(f"/sessions/{session['session_id']}").status_code == 403
        assert other.get(f"/sessions/+{session['session_id']}").status_code == 403
        assert guide.post("/onboarding", json=prompt).json()["id"] == state["id"]
        search = guide.get("/search?language=de").json()
        assert state["worker_id"] not in [item["worker_id"] for item in search]
        all_guides = guide.get("/search?language=de&verified_only=false").json()
        assert state["worker_id"] not in [item["worker_id"] for item in all_guides]
        assert (
            guide.post(
                "/account/profile",
                json={"name": "Updated Guide", "bio": "Kandy local", "phone": "private"},
            ).status_code
            == 200
        )
        assert guide.get(f"/workers/{state['worker_id']}/state").status_code == 404
        private = guide.get("/account").json()
        assert private["worker"]["name"] == "Updated Guide"
        assert private["user"]["bio"] == "Kandy local"
        assert ctx.repos.workers.get(state["worker_id"]).name == "Updated Guide"


def test_admin_controls_visibility_and_revokes_suspended_sessions(world):
    app, ctx, _ = world
    with TestClient(app) as guide, TestClient(app) as owner:
        user = signup(guide, "existing@example.test", "guide", "Ruwan")
        admin(owner, ctx)
        assert (
            owner.post(f"/admin/accounts/{user['id']}/worker", json={"worker_id": 4}).status_code
            == 200
        )
        response = owner.post(
            f"/admin/accounts/{user['id']}/access", json={"enabled": True, "listed": False}
        )
        assert response.status_code == 200
        assert owner.get("/workers/4/state").status_code == 404
        assert 4 not in [item["worker_id"] for item in owner.get("/search?language=de").json()]
        assert guide.get("/account").status_code == 200
        assert (
            owner.post(
                f"/admin/accounts/{user['id']}/access", json={"enabled": False, "listed": False}
            ).status_code
            == 200
        )
        assert guide.get("/account").status_code == 401
        assert (
            guide.post(
                "/auth/login",
                json={"email": user["email"], "password": TEST_PASSWORD, "role": user["role"]},
            ).status_code
            == 401
        )
        assert (
            owner.post(
                f"/admin/accounts/{user['id']}/access", json={"enabled": True, "listed": True}
            ).status_code
            == 200
        )
        assert (
            guide.post(
                "/auth/login",
                json={"email": user["email"], "password": TEST_PASSWORD, "role": user["role"]},
            ).status_code
            == 200
        )
        assert guide.get("/account").json()["verification"] == "verified"
        assert guide.get("/admin/accounts").status_code == 403


def test_expired_badges_are_not_public_verification_or_bookable(world):
    app, ctx, _ = world
    # Synthetic historical badge; the test never issues a production credential.
    ctx.repos.badges.issue(
        1, TargetLanguage.GERMAN, SpeakingLevel.WELCOME, 80, date(2024, 1, 1), date(2025, 1, 1)
    )
    with TestClient(app) as client:
        signup(client, "tourist@example.test")
        assert client.get("/workers/1/state").status_code == 404
        assert (
            client.post(
                "/bookings",
                json={"worker_id": 1, "language": "de", "tourist_name": "Test", "message": "Tour"},
            ).status_code
            == 400
        )


def test_cross_site_forms_cannot_mutate_accounts(world):
    app, _, _ = world
    body = {"email": "tourist@example.test", "name": "Tourist", "password": TEST_PASSWORD}
    with TestClient(app) as client:
        denied = client.get("/account", headers={"Origin": "http://localhost:5174"})
        assert denied.status_code == 401
        assert denied.headers["access-control-allow-origin"] == "http://localhost:5174"
        assert denied.headers["access-control-allow-credentials"] == "true"
        assert client.post("/auth/signup", json=body).status_code == 403
        assert (
            client.post(
                "/auth/signup",
                json=body,
                headers={**HEADERS, "Origin": "https://untrusted.example"},
            ).status_code
            == 403
        )
        assert (
            client.post(
                "/auth/signup", json=body, headers={**HEADERS, "Origin": "http://localhost:5174"}
            ).status_code
            == 200
        )


def test_sessions_expire_and_failed_logins_are_limited(world):
    _, ctx, _ = world
    now = [1000.0]
    service = AccountService(ctx.repos.accounts, clock=lambda: now[0])
    user = service.register("expiry@example.test", "Expiry test", TEST_PASSWORD, "tourist")
    token = service.issue(user)
    assert service.current(token) == user
    now[0] += SESSION_SECONDS + 1
    assert service.current(token) is None
    for _ in range(10):
        with pytest.raises(AuthenticationError, match="incorrect"):
            service.login(user.email, "wrong-password", "test-client")
    with pytest.raises(AuthenticationError, match="Too many"):
        service.login(user.email, TEST_PASSWORD, "test-client")
    now[0] += 901
    assert service.login(user.email, TEST_PASSWORD, "test-client") == user
    with pytest.raises(ValidationError):
        service.register("not-email", "Name", TEST_PASSWORD, "tourist")


def test_linking_an_existing_guide_adopts_their_saved_journey(world):
    app, ctx, db = world
    legacy_intake = IntakeService(
        IntakeRepository(db),
        ctx.repos,
        ctx.roadmap,
        GuidedProfileInterpreter(),
        ctx.clock,
        live=False,
    )
    state = legacy_intake.start(
        "I am a tuk-tuk driver for 8 years in Kandy. I know temple routes well. "
        "I have no German knowledge."
    )
    worker_id = state["worker_id"]
    first_item = ctx.repos.roadmap.list(worker_id, TargetLanguage.GERMAN)[0]
    ctx.roadmap.complete(first_item.id)
    with TestClient(app) as guide, TestClient(app) as owner:
        user = signup(guide, "legacy@example.test", "guide", "Existing Driver")
        admin(owner, ctx)
        linked = owner.post(f"/admin/accounts/{user['id']}/worker", json={"worker_id": worker_id})
        assert linked.status_code == 200, linked.text
        profile = guide.get("/account").json()
        assert profile["conversations"][0]["id"] == state["id"]
        assert guide.get(f"/onboarding/{state['id']}").status_code == 200
        resumed = guide.post("/onboarding", json={"prompt": "Continue my learning"}).json()
        assert resumed["id"] == state["id"]
        assert ctx.repos.roadmap.list(worker_id, TargetLanguage.GERMAN)[0].status.value == "done"
        assert len(ctx.repos.workers.list_all()) == 7


def test_existing_worker_without_an_intake_keeps_their_identity_and_badges(world):
    app, ctx, _ = world
    before = ctx.repos.badges.list_for_worker(4)
    with TestClient(app) as guide, TestClient(app) as owner:
        user = signup(guide, "existing-driver@example.test", "guide", "Existing Driver")
        admin(owner, ctx)
        assert (
            owner.post(f"/admin/accounts/{user['id']}/worker", json={"worker_id": 4}).status_code
            == 200
        )
        state = guide.post(
            "/onboarding",
            json={
                "prompt": "I am a tuk-tuk driver for 8 years in Kandy. "
                "I know temple routes well. I have no German knowledge."
            },
        ).json()
        assert state["stage"] == "ready"
        assert state["worker_id"] == 4
        assert ctx.repos.badges.list_for_worker(4) == before
        assert len(ctx.repos.workers.list_all()) == 6


def test_existing_database_migration_preserves_unowned_booking_history(tmp_path):
    path = tmp_path / "legacy.db"
    legacy_schema = SCHEMA.replace("    tourist_account_id INTEGER REFERENCES accounts(id),\n", "")
    legacy_schema = legacy_schema.replace(
        "    expires_on TEXT NOT NULL,\n"
        "    source TEXT NOT NULL DEFAULT 'exam' CHECK (source IN ('exam', 'admin')),\n"
        "    revoked INTEGER NOT NULL DEFAULT 0",
        "    expires_on TEXT NOT NULL",
    )
    conn = sqlite3.connect(path)
    conn.executescript(legacy_schema)
    conn.execute(
        "INSERT INTO workers (id, name, job, town, support_language) "
        "VALUES (1, 'Existing guide', 'driver', 'Kandy', 'en')"
    )
    conn.execute(
        "INSERT INTO booking_requests "
        "(worker_id, tourist_name, language, message, status, requested_on) "
        "VALUES (1, 'Old traveller', 'de', 'Old trip', 'completed', '2025-01-01')"
    )
    conn.execute(
        "INSERT INTO badges (worker_id, language, level, score, issued_on, expires_on) "
        "VALUES (1, 'de', 2, 85, '2025-01-01', '2027-01-01')"
    )
    conn.commit()
    conn.close()
    db = Database(str(path))
    try:
        ctx = AppContext.create(StubLLM(), db)
        trip = ctx.repos.booking_requests.get(1)
        assert trip.tourist_account_id is None
        assert trip.tourist_name == "Old traveller"
        assert trip.status.value == "completed"
        assert ctx.repos.workers.get(1).name == "Existing guide"
        badge = ctx.repos.badges.list_for_worker(1)[0]
        assert badge.source == "exam"
        assert badge.revoked is False
        assert badge.score == 85
    finally:
        db.close()


def test_only_administrators_can_change_guide_verification(world):
    app, _, _ = world
    body = {"language": "de", "level": 3, "reason": "Qualifications checked"}
    with TestClient(app, headers=HEADERS) as anonymous, TestClient(app) as guide:
        assert anonymous.get("/admin/guides").status_code == 401
        assert anonymous.post("/admin/guides/1/verification", json=body).status_code == 401
        signup(guide, "cannot-verify@example.test", "guide")
        assert guide.get("/admin/guides").status_code == 403
        assert guide.post("/admin/guides/1/verification", json=body).status_code == 403


def test_admin_verification_updates_search_bookings_and_learning_without_fake_exams(world):
    app, ctx, _ = world
    ctx.roadmap.build(1, TargetLanguage.GERMAN, SpeakingLevel.WELCOME, "Existing learning", "test")
    roadmap_before = ctx.repos.roadmap.list(1, TargetLanguage.GERMAN)
    account = AccountService(ctx.repos.accounts).register(
        "approved-guide@example.test", "Nimal", TEST_PASSWORD, "guide"
    )
    ctx.repos.accounts.link_worker(account.id, 1)
    with TestClient(app) as owner, TestClient(app) as traveller:
        actor = admin(owner, ctx)
        signup(traveller, "book-admin-approved@example.test")
        response = owner.post(
            "/admin/guides/1/verification",
            json={
                "language": "de",
                "level": 3,
                "reason": "Existing German qualification checked",
                "validity_days": 90,
            },
        )
        assert response.status_code == 200, response.text
        data = response.json()
        badge = next(item["badge"] for item in data["languages"] if item["language"] == "de")
        assert badge["level"] == 3
        assert badge["source"] == "admin"
        assert badge["score"] is None
        assert data["history"][0]["administrator_id"] == actor.id
        assert data["history"][0]["new_level"] == 3
        listing = next(
            item for item in owner.get("/search?language=de").json() if item["worker_id"] == 1
        )
        assert listing["verified_level"] == 3
        assert listing["verification_source"] == "admin"
        assert (
            traveller.post(
                "/bookings",
                json={
                    "worker_id": 1,
                    "language": "de",
                    "tourist_name": "Test",
                    "message": "Tour",
                },
            ).status_code
            == 200
        )
        journey = JourneyService(ctx.repos, ctx.sessions, ctx.catalogue, ctx.clock, practice=False)
        snapshot = journey.snapshot(1, TargetLanguage.GERMAN)
        assert snapshot["path_complete"] is True
        assert all(level["unlocked"] and level["admin_approved"] for level in snapshot["levels"])
        assert ctx.repos.roadmap.list(1, TargetLanguage.GERMAN) == roadmap_before
        assert ctx.repos.sessions.latest_exam(1, TargetLanguage.GERMAN, SpeakingLevel.GUIDE) is None
        assert ctx.repos.progress.get(1, TargetLanguage.GERMAN).quests_completed == 0
        assert (
            ctx.repos.badges.highest_active_level(
                1, TargetLanguage.GERMAN, TODAY + timedelta(days=91)
            )
            is None
        )


def test_admin_can_lower_then_revoke_levels_without_erasing_original_credentials(world):
    app, ctx, _ = world
    with TestClient(app) as owner:
        admin(owner, ctx)
        for level in (3, 1, None):
            response = owner.post(
                "/admin/guides/4/verification",
                json={
                    "language": "de",
                    "level": level,
                    "reason": f"Adjustment to {level}",
                },
            )
            assert response.status_code == 200, response.text
            assert ctx.repos.badges.highest_active_level(4, TargetLanguage.GERMAN, TODAY) == level
            assert ctx.repos.progress.get(4, TargetLanguage.GERMAN).verified_level == level
        assert owner.get("/workers/4/state").status_code == 404
        assert 4 not in [item["worker_id"] for item in owner.get("/search?language=de").json()]
        original = [b for b in ctx.repos.badges.list_for_worker(4) if b.source == "exam"]
        assert len(original) == 1
        assert original[0].score == 86
        assert original[0].revoked is True
        history = ctx.repos.badges.admin_history(4)
        assert len(history) == 3
        assert history[0]["new_level"] is None
        assert history[1]["previous_level"] == 3
        assert (
            owner.post(
                "/admin/guides/4/verification",
                json={
                    "language": "de",
                    "level": 2,
                    "reason": "Verification restored",
                },
            ).status_code
            == 200
        )
        assert ctx.repos.badges.highest_active_level(4, TargetLanguage.GERMAN, TODAY) == 2


def test_admin_changes_are_language_scoped_and_validated(world):
    app, ctx, _ = world
    with TestClient(app) as owner:
        actor = admin(owner, ctx)
        for language in ("ru", "zh"):
            assert (
                owner.post(
                    "/admin/guides/4/verification",
                    json={
                        "language": language,
                        "level": 2,
                        "reason": "Language qualification checked",
                    },
                ).status_code
                == 200
            )
        assert ctx.repos.badges.highest_active_level(4, TargetLanguage.GERMAN, TODAY) == 2
        for body in (
            {"language": "de", "level": 4, "reason": "Invalid"},
            {"language": "fr", "level": 2, "reason": "Invalid"},
            {"language": "de", "level": 2, "reason": "Invalid", "validity_days": 999},
        ):
            assert owner.post("/admin/guides/4/verification", json=body).status_code == 422
        assert (
            owner.post(
                "/admin/guides/4/verification",
                json={
                    "language": "de",
                    "level": 2,
                    "reason": "   ",
                },
            ).status_code
            == 400
        )
        assert (
            owner.post(
                "/admin/guides/999/verification",
                json={
                    "language": "de",
                    "level": 2,
                    "reason": "Checked",
                },
            ).status_code
            == 404
        )
        service = GuideAdministration(ctx.repos, ctx.clock)
        ctx.repos.administrators.set_enabled(actor.id, False)
        with pytest.raises(AuthorizationError):
            service.adjust(actor, 4, TargetLanguage.GERMAN, SpeakingLevel.GUIDE, "Denied")


def test_console_operator_is_not_a_normal_account(world):
    app, ctx, _ = world
    with TestClient(app, headers=HEADERS) as client:
        invalid = client.post("/admin/auth/login", json={"username": "admin", "password": "wrong"})
        assert invalid.status_code == 401
        actor = admin(client, ctx)
        assert actor.username == "admin"
        assert client.get("/admin/auth/me").json()["administrator"]["username"] == "admin"
        assert client.get("/auth/me").json()["user"] is None
        assert client.get("/account").status_code == 401
        assert client.post("/onboarding", json={"prompt": "driver"}).status_code == 401
        assert ctx.repos.accounts.list_all() == []
        assert client.get("/admin/accounts").json() == []
        assert client.get("/admin/overview").json()["accounts"] == 0
        assert client.get("/admin/overview").json()["workers"] == 6
        assert client.cookies.get(ADMIN_COOKIE_NAME)
        assert client.cookies.get(COOKIE_NAME) is None
        assert (
            client.post("/auth/login", json={"email": "admin", "password": "admin123"}).status_code
            == 401
        )


def test_admin_and_customer_sessions_do_not_replace_or_log_out_each_other(world):
    app, ctx, _ = world
    with TestClient(app) as client:
        user = signup(client, "separate-session@example.test")
        normal_cookie = client.cookies.get(COOKIE_NAME)
        admin(client, ctx)
        assert client.cookies.get(COOKIE_NAME) == normal_cookie
        assert client.get("/auth/me").json()["user"]["id"] == user["id"]
        assert client.post("/auth/logout").status_code == 200
        assert client.get("/auth/me").json()["user"] is None
        assert client.get("/admin/overview").status_code == 200
        assert (
            client.post(
                "/auth/login",
                json={"email": user["email"], "password": TEST_PASSWORD, "role": user["role"]},
            ).status_code
            == 200
        )
        assert client.post("/admin/auth/logout").status_code == 200
        assert client.get("/admin/auth/me").json()["administrator"] is None
        assert client.get("/account").json()["user"]["id"] == user["id"]
        assert client.get("/admin/overview").status_code == 403


def test_admin_can_manage_profiles_and_inspect_learning_across_the_platform(world):
    app, ctx, _ = world
    ctx.roadmap.build(1, TargetLanguage.GERMAN, SpeakingLevel.WELCOME, "Learning", "test")
    session = ctx.sessions.start_quest(1, TargetLanguage.GERMAN)
    ctx.sessions.add_agent_turn(session.id, "Guten Tag!")
    with TestClient(app) as owner, TestClient(app) as guide:
        user = signup(guide, "profile-management@example.test", "guide", "Nimal")
        operator = admin(owner, ctx)
        # Numeric IDs can overlap, because these are intentionally separate identity tables.
        assert operator.id == user["id"]
        assert (
            owner.post(f"/admin/accounts/{user['id']}/worker", json={"worker_id": 1}).status_code
            == 200
        )
        assert (
            owner.post(
                f"/admin/accounts/{user['id']}/profile",
                json={
                    "name": "Updated Nimal",
                    "phone": "private-contact",
                    "country": "Sri Lanka",
                    "bio": "Kandy local",
                },
            ).status_code
            == 200
        )
        assert guide.get("/account").json()["user"]["name"] == "Updated Nimal"
        assert ctx.repos.workers.get(1).name == "Updated Nimal"
        assert owner.get("/admin/sessions").json()[0]["id"] == session.id
        details = owner.get(f"/admin/sessions/{session.id}").json()
        assert details["turns"][0]["text"] == "Guten Tag!"
        assert owner.get("/admin/reviews").status_code == 200
        assert guide.get("/admin/sessions").status_code == 403
        assert owner.get(f"/sessions/{session.id}").status_code == 401
        assert (
            owner.post(
                f"/admin/accounts/{user['id']}/access", json={"enabled": False, "listed": False}
            ).status_code
            == 200
        )
        assert owner.get("/admin/overview").status_code == 200
        assert guide.get("/account").status_code == 401


def test_legacy_admin_accounts_are_retired_without_losing_audit_history(tmp_path):
    path = str(tmp_path / "legacy-admin.db")
    db = Database(path)
    ctx = AppContext.create(StubLLM(), db, clock=lambda: TODAY)
    seed_demo_data(ctx.repos, TODAY)
    db.execute(
        "INSERT INTO accounts (id, email, name, password_hash, role) "
        "VALUES (100, 'old-admin@example.test', 'Previous Admin', 'retired', 'admin')"
    )
    db.execute(
        "INSERT INTO account_sessions (token_hash, account_id, expires_at) "
        "VALUES ('old', 100, 9999999999)"
    )
    db.execute(
        "INSERT INTO guide_verification_events "
        "(worker_id, language, admin_account_id, new_level, reason, created_on) "
        "VALUES (1, 'de', 100, 2, 'Historical approval', '2026-01-01')"
    )
    db.close()
    migrated = Database(path)
    try:
        repos = AppContext.create(StubLLM(), migrated).repos
        assert repos.accounts.list_all() == []
        assert repos.accounts.credentials("old-admin@example.test") is None
        legacy = migrated.query_one("SELECT enabled FROM accounts WHERE id = 100")
        assert legacy["enabled"] == 0
        assert migrated.query_one("SELECT * FROM account_sessions WHERE account_id = 100") is None
        history = repos.badges.admin_history(1)
        assert history[0]["admin_name"] == "Previous Admin"
        assert history[0]["reason"] == "Historical approval"
    finally:
        migrated.close()
