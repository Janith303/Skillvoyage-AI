"""The HTTP API, driven like the frontend would drive it (offline stub model, no key needed)."""

import pytest
from fastapi.testclient import TestClient

from skillvoyage.api import create_app


@pytest.fixture
def client() -> TestClient:
    return TestClient(create_app(use_live=False))


def _answer(client: TestClient, session_id: int, text: str) -> dict:
    response = client.post(
        f"/sessions/{session_id}/answers", json={"text": text, "elapsed_seconds": 5}
    )
    assert response.status_code == 200, response.text
    return response.json()


def test_health_reports_offline_mode(client):
    assert client.get("/health").json() == {"ok": True, "live": False}


def test_workers_and_worker_state(client):
    workers = client.get("/workers").json()
    assert len(workers) == 6
    assert {"id", "name", "job", "town"} <= set(workers[0])

    state = client.get("/workers/1/state", params={"language": "de"}).json()
    assert state["worker"]["name"] == "Nimal"
    assert state["roadmap"] == []
    assert isinstance(state["badges"], list)


def test_interview_runs_to_a_finished_state(client):
    started = client.post("/sessions", json={"kind": "interview", "worker_id": 1}).json()
    assert started["status"] == "active"
    assert started["agent_text"]
    session_id = started["session_id"]

    first = _answer(client, session_id, "I drive a tuk-tuk in Kandy.")
    assert first["status"] == "active"
    second = _answer(client, session_id, "Mostly German tourists in winter.")
    assert second["status"] == "finalized"

    detail = client.get(f"/sessions/{session_id}").json()
    assert detail["session"]["kind"] == "interview"
    assert detail["session"]["status"] == "finalized"
    assert detail["session"]["outcome"]["strengths"]
    speakers = [t["speaker"] for t in detail["turns"]]
    assert speakers[0] == "agent"
    assert "worker" in speakers


def test_placement_then_quest_uses_the_roadmap(client):
    placement = client.post(
        "/sessions", json={"kind": "placement", "worker_id": 1, "language": "de"}
    ).json()
    _answer(client, placement["session_id"], "Guten Tag! Ich komme aus Kandy.")
    done = _answer(client, placement["session_id"], "Gehen Sie geradeaus zum Bahnhof.")
    assert done["status"] == "finalized"

    roadmap = client.get("/workers/1/state", params={"language": "de"}).json()["roadmap"]
    assert len(roadmap) == 6
    assert roadmap[0]["status"] == "pending"

    quest = client.post(
        "/sessions", json={"kind": "quest", "worker_id": 1, "language": "de"}
    ).json()
    assert quest["status"] == "active"
    _answer(client, quest["session_id"], "Der Tempel ist zehn Minuten weit.")
    finished = _answer(client, quest["session_id"], "Vierhundert Rupien, bitte.")
    assert finished["status"] == "finalized"
    assert finished["result"]["passed"] is True
    assert finished["feedback"] is None or finished["feedback"]["feedback"]


def test_exam_is_refused_with_a_readable_reason(client):
    response = client.post(
        "/sessions", json={"kind": "exam", "worker_id": 1, "language": "de", "level": 2}
    )
    assert response.status_code == 400
    assert "Not ready" in response.json()["detail"]


def test_unknown_worker_is_not_found(client):
    response = client.get("/workers/999/state")
    assert response.status_code == 404
    assert "not found" in response.json()["detail"].lower()


def test_invalid_session_kind_is_a_plain_400(client):
    response = client.post("/sessions", json={"kind": "party", "worker_id": 1})
    assert response.status_code == 400
    assert isinstance(response.json()["detail"], str)


def test_empty_answer_is_rejected(client):
    started = client.post("/sessions", json={"kind": "interview", "worker_id": 1}).json()
    response = client.post(f"/sessions/{started['session_id']}/answers", json={"text": "   "})
    assert response.status_code == 400


def test_search_lists_verified_workers_with_strength_status(client):
    results = client.get("/search", params={"language": "de", "town": "Kandy"}).json()
    names = [r["name"] for r in results]
    assert names == ["Ruwan", "Chaminda"]  # Nimal holds no German badge yet
    assert results[0]["strengths_status"] == "self-described"
    assert results[0]["verified_level"] >= 1


def test_review_is_validated_and_summarised(client):
    assert (
        client.post(
            "/reviews", json={"worker_id": 4, "language": "de", "rating": 6, "comment": ""}
        ).status_code
        == 400
    )
    ok = client.post(
        "/reviews",
        json={"worker_id": 4, "language": "de", "rating": 3, "comment": "Directions were unclear."},
    )
    assert ok.status_code == 200
    assert isinstance(ok.json()["summary"], str)
