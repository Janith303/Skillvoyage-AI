"""Routes the frontend needs besides onboarding: workers, worker state, reviews and search."""

from datetime import date

import pytest
from fastapi.testclient import TestClient

from skillvoyage.agents import AppContext
from skillvoyage.agents.intake_profiler import GuidedProfileInterpreter
from skillvoyage.audio import AudioClip, Transcript
from skillvoyage.domain.learning import SessionStatus
from skillvoyage.domain.models import SpeakingLevel, TargetLanguage
from skillvoyage.llm.stub import StubLLM
from skillvoyage.orchestrator import LearningPlatform, TurnOutcome
from skillvoyage.services.accounts import AccountService
from skillvoyage.services.intake import IntakeService
from skillvoyage.storage import Database
from skillvoyage.storage.intake import IntakeRepository
from skillvoyage.storage.seed import seed_demo_data
from skillvoyage.web.api import create_api
from tests.http_helpers import login_test_guide, login_test_tourist

TODAY = date(2026, 11, 22)


@pytest.fixture
def client():
    db = Database(check_same_thread=False)
    ctx = AppContext.create(StubLLM(), db, clock=lambda: TODAY)
    seed_demo_data(ctx.repos, TODAY)
    for worker_id in (4, 5, 6):
        worker = ctx.repos.workers.get(worker_id)
        user = AccountService(ctx.repos.accounts).register(
            f"public{worker_id}@example.test", worker.name, "test-worker-password", "guide"
        )
        ctx.repos.accounts.link_worker(user.id, worker_id)
    intake = IntakeService(
        IntakeRepository(db),
        ctx.repos,
        ctx.roadmap,
        GuidedProfileInterpreter(),
        ctx.clock,
        live=False,
    )
    with TestClient(create_api(ctx, intake)) as test_client:
        login_test_guide(test_client, ctx)
        yield test_client
    db.close()


def test_lists_only_registered_level_two_workers(client):
    names = [w["name"] for w in client.get("/workers").json()]
    assert names == ["Ruwan", "Dilini"]


def test_worker_state_has_roadmap_and_badges(client):
    state = client.get("/workers/4/state", params={"language": "de"}).json()
    assert state["worker"]["name"] == "Ruwan"
    assert state["roadmap"] == []
    assert isinstance(state["badges"], list)


def test_unknown_worker_is_not_found(client):
    assert client.get("/workers/999/state").status_code == 404


def test_search_lists_verified_workers_only(client):
    results = client.get("/search", params={"language": "de", "town": "Kandy"}).json()
    assert [r["name"] for r in results] == [
        "Ruwan"
    ]  # Level 1 and unregistered workers remain private
    assert results[0]["strengths_status"] == "self-described"


def test_review_is_validated_and_summarised(client):
    login_test_tourist(client)
    too_high = client.post(
        "/reviews", json={"worker_id": 4, "language": "de", "rating": 6, "comment": ""}
    )
    assert too_high.status_code == 422  # FastAPI's validation status, as the other routes use

    unbooked = client.post(
        "/reviews", json={"booking_id": 999, "rating": 3, "comment": "Directions were unclear."}
    )
    assert unbooked.status_code == 404  # a review needs a real booking (see test_bookings.py)


def test_exam_is_refused_before_the_roadmap_is_done(client):
    response = client.post(
        "/sessions",
        json={"worker_id": 1, "language": "de", "kind": "exam", "level": 2},
    )
    assert response.status_code == 400
    assert isinstance(response.json()["detail"], str)


def test_voice_answers_are_transcribed_and_agent_lines_can_be_played(monkeypatch):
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
    ctx.roadmap.build(1, TargetLanguage.GERMAN, SpeakingLevel.WELCOME, "Voice test", "test")
    session = ctx.sessions.start_quest(1, TargetLanguage.GERMAN)
    agent_turn = ctx.sessions.add_agent_turn(
        session.id,
        "Guten Tag!",
        english_meaning="Hello!",
        sinhala_meaning="ආයුබෝවන්!",
        pronunciation="Goo-ten tahk!",
    )
    transcribed: list[tuple[bytes, str | None, str]] = []
    spoken: list[tuple[str, str]] = []
    replies: list[tuple[int, str, float | None, str | None]] = []
    chinese_prompt = "你好！你叫什么名字？你来自哪里？"  # noqa: RUF001
    chinese_reply = "你好，我来自康提。"  # noqa: RUF001

    class FakeSTT:
        name = "test-stt"

        def transcribe(self, clip, language=None):
            transcribed.append((clip.data, language, clip.format))
            text = chinese_reply if language == "zh" else "Guten Tag"
            return Transcript(text, self.name)

    class FakeTTS:
        def synthesize(self, text, language):
            spoken.append((text, language))
            return AudioClip(b"test-mp3", "mp3")

    def fake_reply(_platform, session_id, text, elapsed_seconds=None, *, feedback_language=None):
        replies.append((session_id, text, elapsed_seconds, feedback_language))
        return TurnOutcome(session_id, SessionStatus.ACTIVE, "Willkommen!")

    monkeypatch.setattr(LearningPlatform, "reply", fake_reply)
    app = create_api(ctx, intake, stt=FakeSTT(), tts=FakeTTS())
    with TestClient(app) as test_client:
        login_test_guide(test_client, ctx)
        details = test_client.get(f"/sessions/{session.id}").json()
        assert details["voice_input_enabled"]
        assert details["voice_output_enabled"]
        assert details["turns"][0]["text"] == "Guten Tag!"
        assert details["turns"][0]["english_meaning"] == "Hello!"
        assert details["turns"][0]["sinhala_meaning"] == "ආයුබෝවන්!"
        assert details["turns"][0]["pronunciation"] == "Goo-ten tahk!"

        response = test_client.post(
            f"/sessions/{session.id}/voice-answers?ui_language=si",
            content=b"recording",
            headers={"content-type": "audio/webm;codecs=opus"},
        )
        assert response.status_code == 200
        assert response.json()["transcript"] == "Guten Tag"
        assert transcribed == [(b"recording", "de", "webm")]
        assert replies == [(session.id, "Guten Tag", None, "Sinhala")]

        wav_response = test_client.post(
            f"/sessions/{session.id}/voice-answers",
            content=b"wav-recording",
            headers={"content-type": "audio/wav"},
        )
        assert wav_response.status_code == 200
        assert transcribed[-1] == (b"wav-recording", "de", "wav")

        typed_response = test_client.post(
            f"/sessions/{session.id}/answers",
            json={"text": "Guten Tag", "ui_language": "en"},
        )
        assert typed_response.status_code == 200
        assert replies[-1] == (session.id, "Guten Tag", None, "English")

        audio = test_client.get(f"/sessions/{session.id}/turns/{agent_turn.index}/audio")
        assert audio.status_code == 200
        assert audio.headers["content-type"] == "audio/mpeg"
        assert audio.content == b"test-mp3"
        assert spoken == [("Guten Tag!", "de")]

        placement = intake.start(
            "I'm a tuk tuk driver and I need to learn Chinese for my Chinese customers."
        )
        placement = intake.reply(placement["id"], "8 years", placement["revision"])
        placement = intake.reply(
            placement["id"],
            "I know Kandy well, including the temple and station routes.",
            placement["revision"],
        )
        placement = intake.reply(placement["id"], "I know a few phrases.", placement["revision"])
        assert placement["stage"] == "placement"
        owner_id = test_client.get("/auth/me").json()["user"]["id"]
        ctx.repos.accounts.own_intake(owner_id, placement["id"])
        loaded = test_client.get(f"/onboarding/{placement['id']}").json()
        assert loaded["voice_input_enabled"]
        assert loaded["voice_output_enabled"]

        prompt_audio = test_client.get(
            f"/onboarding/{placement['id']}/prompt-audio",
            params={"revision": placement["revision"]},
        )
        assert prompt_audio.status_code == 200
        assert spoken[-1] == (chinese_prompt, "zh")

        placement_voice = test_client.post(
            f"/onboarding/{placement['id']}/voice-answers",
            params={"revision": placement["revision"], "ui_language": "si"},
            content=b"placement recording",
            headers={"content-type": "audio/wav"},
        )
        assert placement_voice.status_code == 200
        assert placement_voice.json()["transcript"] == chinese_reply
        assert transcribed[-1] == (b"placement recording", "zh", "wav")
        assert placement_voice.json()["conversation"]["messages"][-2]["text"] == chinese_reply
    db.close()
