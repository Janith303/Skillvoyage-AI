"""Selectable missions, assessment gates, honest practice results and scoped coaching."""

from dataclasses import replace
from datetime import UTC, date, datetime, timedelta

import pytest
from fastapi.testclient import TestClient

from skillvoyage.agents import AppContext
from skillvoyage.agents.intake_profiler import GuidedProfileInterpreter
from skillvoyage.agents.learning_coach import run_learning_coach
from skillvoyage.domain.models import SpeakingLevel, TargetLanguage
from skillvoyage.llm import ScriptedLLM, say, tool_call
from skillvoyage.llm.stub import StubLLM
from skillvoyage.services.intake import IntakeService
from skillvoyage.services.journey import JourneyService
from skillvoyage.storage import Database
from skillvoyage.storage.intake import IntakeRepository
from skillvoyage.web.api import create_api
from tests.http_helpers import login_test_guide


@pytest.fixture
def journey_setup():
    db = Database(check_same_thread=False)
    ctx = AppContext.create(StubLLM(), db, clock=lambda: date(2026, 11, 22))
    intake = IntakeService(
        IntakeRepository(db),
        ctx.repos,
        ctx.roadmap,
        GuidedProfileInterpreter(),
        ctx.clock,
        live=False,
    )
    state = intake.start(
        "I am a tuk-tuk driver for 8 years in Kandy. I know the temple routes well. "
        "I have no German knowledge.",
    )
    assert state["stage"] == "ready"
    with TestClient(create_api(ctx, intake)) as client:
        login_test_guide(client, ctx)
        yield client, ctx, intake, state
    db.close()


def _journey(client, state):
    response = client.get(f"/onboarding/{state['id']}/journey")
    assert response.status_code == 200
    return response.json()


def test_can_choose_second_quest_and_resume_without_duplicate_session(journey_setup):
    client, ctx, _, state = journey_setup
    quest = _journey(client, state)["levels"][0]["quests"][1]
    body = {"worker_id": state["worker_id"], "language": "de", "roadmap_item_id": quest["id"]}
    first = client.post("/sessions", json=body).json()
    second = client.post("/sessions", json=body).json()
    assert first["session_id"] == second["session_id"]
    assert ctx.sessions.get(first["session_id"]).quest_id == "prices-l1"


def test_higher_levels_and_foreign_quests_cannot_be_opened(journey_setup):
    client, _, intake, state = journey_setup
    journey = _journey(client, state)
    assert not journey["levels"][1]["unlocked"]
    locked = journey["levels"][1]["quests"][0]
    result = client.post(
        "/sessions",
        json={
            "worker_id": state["worker_id"],
            "language": "de",
            "roadmap_item_id": locked["id"],
        },
    )
    assert result.status_code == 400
    other = intake.start("I am a driver for 2 years in Kandy. I know local roads. No German yet.")
    result = client.post(
        "/sessions",
        json={
            "worker_id": other["worker_id"],
            "language": "de",
            "roadmap_item_id": journey["levels"][0]["quests"][0]["id"],
        },
    )
    assert result.status_code == 403


def test_assessment_requires_completed_quests_and_timing(journey_setup):
    client, ctx, _, state = journey_setup
    body = {"worker_id": state["worker_id"], "language": "de", "kind": "exam", "level": 1}
    assert client.post("/sessions", json=body).status_code == 400
    for item in ctx.repos.roadmap.list(state["worker_id"], TargetLanguage.GERMAN):
        if item.level == SpeakingLevel.WELCOME:
            ctx.roadmap.complete(item.id)
    exam = client.post("/sessions", json=body).json()
    assert client.post("/sessions", json=body).json()["session_id"] == exam["session_id"]
    answer = f"/sessions/{exam['session_id']}/answers"
    assert client.post(answer, json={"text": "Hallo"}).status_code == 400
    assert client.post(answer, json={"text": "Hallo", "elapsed_seconds": -1}).status_code == 422


def test_practice_assessments_unlock_path_but_never_create_verified_badges(journey_setup):
    client, ctx, _, state = journey_setup
    for level in (1, 2, 3):
        for item in ctx.repos.roadmap.list(state["worker_id"], TargetLanguage.GERMAN):
            if int(item.level) == level:
                ctx.roadmap.complete(item.id)
        response = client.post(
            "/sessions",
            json={
                "worker_id": state["worker_id"],
                "language": "de",
                "kind": "exam",
                "level": level,
            },
        )
        assert response.status_code == 200
        session_id = response.json()["session_id"]
        for text in ("Guten Tag!", "Danke schön!"):
            response = client.post(
                f"/sessions/{session_id}/answers",
                json={
                    "text": text,
                    "elapsed_seconds": 1,
                },
            )
            assert response.status_code == 200
        assert response.json()["result"]["practice"] is True
        assert response.json()["result"]["passed"] is True
        assert _journey(client, state)["levels"][level - 1]["passed"]
    assert _journey(client, state)["path_complete"]
    assert ctx.repos.badges.list_for_worker(state["worker_id"]) == []
    assert ctx.repos.progress.get(state["worker_id"], TargetLanguage.GERMAN).verified_level is None


def test_server_time_cannot_be_reset_by_sending_zero_elapsed(journey_setup):
    client, ctx, _, state = journey_setup
    moment = datetime(2026, 11, 22, tzinfo=UTC)
    ctx.sessions._timer = lambda: moment
    for item in ctx.repos.roadmap.list(state["worker_id"], TargetLanguage.GERMAN):
        if item.level == SpeakingLevel.WELCOME:
            ctx.roadmap.complete(item.id)
    exam = client.post(
        "/sessions",
        json={
            "worker_id": state["worker_id"],
            "language": "de",
            "kind": "exam",
            "level": 1,
        },
    ).json()
    moment += timedelta(seconds=46)
    response = client.post(
        f"/sessions/{exam['session_id']}/answers",
        json={
            "text": "late answer",
            "elapsed_seconds": 0,
        },
    )
    assert response.status_code == 200
    answer = ctx.sessions.turns(exam["session_id"])[1]
    assert answer.timed_out
    assert answer.text == ""


def test_coach_recommends_current_level_and_saves_requested_repeat_practice(journey_setup):
    client, ctx, intake, state = journey_setup
    route = f"/onboarding/{state['id']}/coach"
    response = client.post(
        route,
        json={"message": "Help me with prices", "ui_language": "si"},
    )
    assert response.status_code == 200
    assert "ගමන් ගාස්තුව" in response.json()["reply"]
    recommended = response.json()["recommended_item_id"]
    assert ctx.repos.roadmap.get(recommended).quest_id == "prices-l1"
    ctx.roadmap.complete(recommended)
    response = client.post(route, json={"message": "Add extra prices practice"})
    assert "This fits your Level" in response.json()["reply"]
    repeated = response.json()["recommended_item_id"]
    assert repeated != recommended
    assert ctx.repos.roadmap.get(repeated).added_by == "learning_coach"
    again = client.post(route, json={"message": "Add extra prices practice"})
    assert again.json()["recommended_item_id"] == repeated
    assert len(intake.get(state["id"])["coach_messages"]) == 6


def test_optional_coach_practice_does_not_reduce_progress_and_completion_advances_it(
    journey_setup,
):
    client, ctx, _, state = journey_setup
    before = _journey(client, state)
    response = client.post(
        f"/onboarding/{state['id']}/coach",
        json={"message": "Add extra prices practice"},
    )
    assert response.status_code == 200
    item_id = response.json()["recommended_item_id"]

    after_adding = _journey(client, state)
    assert after_adding["total_quests"] == before["total_quests"]
    assert after_adding["completed_quests"] == before["completed_quests"]

    ctx.roadmap.complete(item_id)
    after_completion = _journey(client, state)
    assert after_completion["total_quests"] == before["total_quests"]
    assert after_completion["completed_quests"] == before["completed_quests"] + 1


def test_coach_tools_cannot_insert_locked_advanced_practice(journey_setup):
    _, ctx, _, state = journey_setup
    llm = ScriptedLLM(
        [
            tool_call("get_learning_plan"),
            tool_call("add_focused_practice", quest_id="complaints-l3"),
            say("That level is locked; let's practise the basics first."),
        ]
    )
    original = len(ctx.repos.roadmap.list(state["worker_id"], TargetLanguage.GERMAN))
    response = run_learning_coach(
        replace(ctx, llm=llm),
        JourneyService(ctx.repos, ctx.sessions, ctx.catalogue, ctx.clock, practice=True),
        state["worker_id"],
        TargetLanguage.GERMAN,
        state["profile"],
        [],
        "Skip to advanced",
    )
    assert response["recommended_item_id"] is None
    assert len(ctx.repos.roadmap.list(state["worker_id"], TargetLanguage.GERMAN)) == original


def test_live_exam_path_issues_real_badges_instead_of_preview_credits(journey_setup):
    _, ctx, intake, state = journey_setup
    intake.live = True  # Scripted grading exercises the real certification path without a provider.
    with TestClient(create_api(ctx, intake)) as client:
        login_test_guide(client, ctx)
        for level in (1, 2, 3):
            for item in ctx.repos.roadmap.list(state["worker_id"], TargetLanguage.GERMAN):
                if int(item.level) == level:
                    ctx.roadmap.complete(item.id)
            exam = client.post(
                "/sessions",
                json={
                    "worker_id": state["worker_id"],
                    "language": "de",
                    "kind": "exam",
                    "level": level,
                },
            )
            assert exam.status_code == 200
            session_id = exam.json()["session_id"]
            for text in ("Guten Tag!", "Vielen Dank!"):
                response = client.post(
                    f"/sessions/{session_id}/answers",
                    json={
                        "text": text,
                        "elapsed_seconds": 1,
                    },
                )
            assert response.json()["result"]["practice"] is False
        assert len(ctx.repos.badges.list_for_worker(state["worker_id"])) == 3
        assert _journey(client, state)["path_complete"]


@pytest.mark.parametrize(
    (
        "name",
        "language",
        "greeting",
        "english_meaning",
        "sinhala_meaning",
        "pronunciation",
    ),
    [
        (
            "Russian",
            "ru",
            "Здравствуйте",
            "Hello! What is your name?",
            "ආයුබෝවන්! ඔබේ නම කුමක්ද?",
            "Zdravstvuyte! Kak vas zovut?",
        ),
        (
            "Chinese",
            "zh",
            "你好",
            "Hello! What is your name?",
            "ආයුබෝවන්! ඔබේ නම කුමක්ද?",
            "Nǐ hǎo! Nǐ jiào shénme míngzi?",
        ),
    ],
)
def test_guided_quests_include_meanings_in_the_workers_selected_language(
    journey_setup, name, language, greeting, english_meaning, sinhala_meaning, pronunciation
):
    client, _, intake, original = journey_setup
    state = intake.start(
        f"I am a driver for 8 years in Kandy. I know the local routes well. No {name} yet.",
        worker_id=original["worker_id"],
    )
    response = client.post(
        "/sessions",
        json={
            "worker_id": state["worker_id"],
            "language": language,
            "kind": "quest",
        },
    )
    assert response.status_code == 200
    assert greeting in response.json()["agent_text"]
    details = client.get(f"/sessions/{response.json()['session_id']}").json()
    assert details["turns"][0]["english_meaning"] == english_meaning
    assert details["turns"][0]["sinhala_meaning"] == sinhala_meaning
    assert details["turns"][0]["pronunciation"] == pronunciation
