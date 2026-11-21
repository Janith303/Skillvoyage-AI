"""Routes the frontend needs besides onboarding: workers, worker state, reviews and search."""

from datetime import date

import pytest
from fastapi.testclient import TestClient

from skillvoyage.agents import AppContext
from skillvoyage.agents.intake_profiler import GuidedProfileInterpreter
from skillvoyage.llm.stub import StubLLM
from skillvoyage.services.intake import IntakeService
from skillvoyage.storage import Database
from skillvoyage.storage.intake import IntakeRepository
from skillvoyage.storage.seed import seed_demo_data
from skillvoyage.web.api import create_api

TODAY = date(2026, 11, 22)


@pytest.fixture
def client():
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
    with TestClient(create_api(ctx, intake)) as test_client:
        yield test_client
    db.close()


def test_lists_the_seeded_workers(client):
    names = [w["name"] for w in client.get("/workers").json()]
    assert len(names) == 6
    assert "Nimal" in names


def test_worker_state_has_roadmap_and_badges(client):
    state = client.get("/workers/1/state", params={"language": "de"}).json()
    assert state["worker"]["name"] == "Nimal"
    assert state["roadmap"] == []
    assert isinstance(state["badges"], list)


def test_unknown_worker_is_not_found(client):
    assert client.get("/workers/999/state").status_code == 404


def test_search_lists_verified_workers_only(client):
    results = client.get("/search", params={"language": "de", "town": "Kandy"}).json()
    assert [r["name"] for r in results] == ["Ruwan", "Chaminda"]  # Nimal holds no badge yet
    assert results[0]["strengths_status"] == "self-described"


def test_review_is_validated_and_summarised(client):
    too_high = client.post(
        "/reviews", json={"worker_id": 4, "language": "de", "rating": 6, "comment": ""}
    )
    assert too_high.status_code == 422  # FastAPI's validation status, as the other routes use

    ok = client.post(
        "/reviews",
        json={"worker_id": 4, "language": "de", "rating": 3, "comment": "Directions were unclear."},
    )
    assert ok.status_code == 200
    assert isinstance(ok.json()["summary"], str)


def test_exam_is_refused_before_the_roadmap_is_done(client):
    response = client.post(
        "/sessions",
        json={"worker_id": 1, "language": "de", "kind": "exam", "level": 2},
    )
    assert response.status_code == 400
    assert isinstance(response.json()["detail"], str)
