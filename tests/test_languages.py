"""Sinhala script and Singlish: the offline matcher reads them, and the agents are told to."""

import json
from datetime import date

import pytest
from fastapi.testclient import TestClient

from skillvoyage.agents import AppContext
from skillvoyage.agents.intake_profiler import (
    GuidedProfileInterpreter,
    LiveProfileInterpreter,
)
from skillvoyage.agents.language_note import WORKER_LANGUAGE_NOTE
from skillvoyage.domain.intake import IntakeMessage, IntakeProfile
from skillvoyage.domain.models import JobType, TargetLanguage
from skillvoyage.llm import ScriptedLLM, say
from skillvoyage.llm.stub import StubLLM
from skillvoyage.services.intake import IntakeService
from skillvoyage.services.intake_copy import SINHALA, writes_sinhala
from skillvoyage.storage import Database
from skillvoyage.storage.intake import IntakeRepository
from skillvoyage.web.api import create_api
from tests.http_helpers import login_test_admin

EMPTY = IntakeProfile(
    goal="",
    job=None,
    language=None,
    experience="",
    areas=(),
    local_knowledge="",
    knowledge=None,
    knowledge_note="",
)


def _guided(text: str, awaiting: str = "job") -> IntakeProfile:
    return GuidedProfileInterpreter().extract(EMPTY, [IntakeMessage("user", text)], awaiting)


def test_singlish_driver_and_german_are_understood_offline():
    result = _guided("mama tuk tuk driver, German ugannanna oni")
    assert result.job is JobType.DRIVER
    assert result.language is TargetLanguage.GERMAN


def test_sinhala_script_driver_and_german_are_understood_offline():
    result = _guided("මම රියදුරු. ජර්මන් ඉගෙන ගන්න ඕනේ")
    assert result.job is JobType.DRIVER
    assert result.language is TargetLanguage.GERMAN


def test_sinhala_is_never_mistaken_for_a_target_language():
    result = _guided("මම ගාල්ලේ ඉන්නවා, රියදුරු", awaiting="job")
    assert result.language is None


@pytest.fixture
def intake_app():
    db = Database(check_same_thread=False)
    ctx = AppContext.create(StubLLM(), db, clock=lambda: date(2026, 11, 22))
    service = IntakeService(
        IntakeRepository(db),
        ctx.repos,
        ctx.roadmap,
        GuidedProfileInterpreter(),
        ctx.clock,
        live=False,
    )
    yield service, ctx
    db.close()


@pytest.fixture
def service(intake_app):
    return intake_app[0]


def test_sinhala_script_and_singlish_are_detected_but_plain_english_is_not():
    assert writes_sinhala("mama tuk tuk driver, German ugannanna oni")
    assert writes_sinhala("මම රියදුරු")
    assert not writes_sinhala("I am a tuk tuk driver and I need German for my customers")
    assert not writes_sinhala("mama driver")  # one Singlish word is not enough


def test_singlish_worker_gets_the_coach_questions_in_sinhala(service):
    state = service.start("mama tuk tuk driver, German ugannanna oni")
    assert state["reply_language"] == "si"
    assert state["messages"][-1]["text"].endswith(SINHALA["experience"])


def test_sinhala_reply_language_sticks_for_later_english_answers(service):
    state = service.start("mama tuk tuk driver, German ugannanna oni")
    state = service.reply(state["id"], "I have driven for 8 years.", state["revision"])
    assert state["reply_language"] == "si"
    assert state["messages"][-1]["text"].endswith(SINHALA["areas"])


def test_english_worker_keeps_english_coach_questions(service):
    state = service.start("I'm a tuk tuk driver and I need German for my customers.")
    assert state["reply_language"] == "en"
    assert state["messages"][-1]["text"].endswith(
        "How long have you been doing this work? Tell me a little about your experience."
    )


def test_sinhala_switch_chooses_sinhala_replies_even_for_english_text(service):
    state = service.start(
        "I'm a tuk tuk driver and I need German for my customers.",
        language="si",
    )
    assert state["reply_language"] == "si"
    assert state["messages"][-1]["text"].endswith(SINHALA["experience"])


def test_http_sinhala_switch_reaches_the_coach_questions(intake_app):
    service, ctx = intake_app
    with TestClient(create_api(ctx, service)) as client:
        login_test_admin(client, ctx)
        response = client.post(
            "/onboarding",
            json={
                "prompt": "I'm a tuk tuk driver and I need German for my customers.",
                "language": "si",
            },
        )
        assert response.status_code == 200
        state = response.json()
        assert state["reply_language"] == "si"
        response = client.post(
            f"/onboarding/{state['id']}/answers",
            json={"text": "8 years", "revision": state["revision"], "language": "si"},
        )
        assert response.status_code == 200
        assert response.json()["messages"][-1]["text"].endswith(SINHALA["areas"])


def test_agents_are_told_about_singlish_and_sinhala_script():
    llm = ScriptedLLM(
        [
            say(
                json.dumps(
                    {
                        "goal": "",
                        "job": None,
                        "language": None,
                        "experience": "",
                        "areas": [],
                        "local_knowledge": "",
                        "knowledge": None,
                        "knowledge_note": "",
                    }
                )
            )
        ]
    )
    LiveProfileInterpreter(llm).extract(EMPTY, [IntakeMessage("user", "mama driver")], "job")
    system = llm.requests[0][0][0].content
    assert WORKER_LANGUAGE_NOTE.strip() in system
    assert "Singlish" in system
    assert "NOT evidence" in system
