"""Local HTTP API connecting the React interview to shared memory and learning agents."""

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from dataclasses import asdict, replace
from threading import RLock
from typing import Any, Literal

from fastapi import FastAPI, Query, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse, Response
from pydantic import BaseModel, Field
from starlette.concurrency import run_in_threadpool

from skillvoyage.agents import AppContext
from skillvoyage.agents.intake_profiler import GuidedProfileInterpreter, LiveProfileInterpreter
from skillvoyage.agents.learning_coach import run_learning_coach
from skillvoyage.audio import (
    AudioClip,
    FallbackSTT,
    SpeechToText,
    TextToSpeech,
    build_stt_clients,
    build_tts,
)
from skillvoyage.config import Settings, WebSettings
from skillvoyage.domain.booking import BookingRequest
from skillvoyage.domain.intake import ProfileInterpreter
from skillvoyage.domain.learning import SessionKind, Speaker
from skillvoyage.domain.models import SpeakingLevel, TargetLanguage
from skillvoyage.errors import (
    AudioError,
    AuthenticationError,
    AuthorizationError,
    ConfigurationError,
    LLMError,
    NotFoundError,
    SkillVoyageError,
    ValidationError,
)
from skillvoyage.llm.factory import build_llm
from skillvoyage.llm.stub import StubLLM
from skillvoyage.orchestrator import LearningPlatform, TurnOutcome
from skillvoyage.services.assistant import answer as assistant_answer
from skillvoyage.services.bookings import BookingService
from skillvoyage.services.exams import ExamService
from skillvoyage.services.intake import IntakeService
from skillvoyage.services.journey import JourneyService
from skillvoyage.services.knowledge import LocalKnowledge
from skillvoyage.storage.database import Database
from skillvoyage.storage.intake import IntakeRepository
from skillvoyage.storage.seed import seed_demo_data
from skillvoyage.tuning import Tuning
from skillvoyage.web.accounts import AccountAccess, install_account_routes


class OpeningPrompt(BaseModel):
    """The home page's only required input."""

    prompt: str = Field(min_length=1, max_length=4000)
    # The site language the worker chose; None leaves the choice to what they write.
    language: Literal["en", "si"] | None = None


class InterviewAnswer(BaseModel):
    """A worker answer tied to the revision the user actually saw."""

    text: str = Field(min_length=1, max_length=4000)
    revision: int = Field(ge=0)
    language: Literal["en", "si"] | None = None


class SessionStart(BaseModel):
    """Start a learning quest once a profile and roadmap exist."""

    worker_id: int
    language: TargetLanguage
    kind: Literal["quest", "exam"] = "quest"
    level: SpeakingLevel | None = None
    roadmap_item_id: int | None = Field(default=None, gt=0)


class SessionAnswer(BaseModel):
    """One answer to a practice conversation."""

    text: str = Field(min_length=1, max_length=4000)
    elapsed_seconds: float | None = Field(default=None, ge=0, allow_inf_nan=False)
    ui_language: Literal["en", "si"] = "en"


_MAX_AUDIO_BYTES = 10 * 1024 * 1024
_FEEDBACK_LANGUAGES: dict[Literal["en", "si"], Literal["English", "Sinhala"]] = {
    "en": "English",
    "si": "Sinhala",
}
_AUDIO_FORMATS = {
    "audio/webm": "webm",
    "audio/ogg": "ogg",
    "audio/wav": "wav",
    "audio/x-wav": "wav",
    "audio/mpeg": "mp3",
    "audio/mp3": "mp3",
    "audio/mp4": "mp4",
    "audio/m4a": "m4a",
}


class CoachQuestion(BaseModel):
    """A learner's request for level-aware help or focused extra practice."""

    message: str = Field(min_length=1, max_length=4000)
    ui_language: Literal["en", "si"] = "en"


class AssistantQuestion(BaseModel):
    """A tourist's question for the travel assistant."""

    message: str = Field(min_length=1, max_length=500)


class ReviewBody(BaseModel):
    """A tourist's review of one completed trip. Only completed bookings can be reviewed."""

    booking_id: int = Field(gt=0)
    rating: int = Field(ge=1, le=5)
    comment: str = Field(default="", max_length=500)


class BookingRequestBody(BaseModel):
    """A tourist asks a guide for a trip."""

    worker_id: int
    tourist_name: str = Field(min_length=1, max_length=60)
    language: TargetLanguage
    message: str = Field(min_length=1, max_length=500)


class GuideAnswer(BaseModel):
    """A guide accepts or declines a request."""

    worker_id: int
    accept: bool


class GuideIdentity(BaseModel):
    """Identifies the guide acting on a booking (demo: no login yet)."""

    worker_id: int


def create_api(
    ctx: AppContext | None = None,
    intake: IntakeService | None = None,
    stt: SpeechToText | None = None,
    tts: TextToSpeech | None = None,
) -> FastAPI:
    """Build the local API; tests inject offline dependencies and an in-memory database."""
    owned_db: Database | None = None
    live = False
    include_drafts = False
    if ctx is None:
        settings = Settings.from_env()
        include_drafts = settings.show_draft_knowledge
        live = bool(settings.providers)
        llm = build_llm(settings) if live else StubLLM()
        if stt is None:
            stt_clients = build_stt_clients(settings)
            if stt_clients:
                stt = FallbackSTT(stt_clients)
        if tts is None:
            tts = build_tts(settings)
        owned_db = Database(settings.db_path, check_same_thread=False)
        ctx = AppContext.create(llm, owned_db, tuning=Tuning.load(settings.tuning_path))
        if not ctx.repos.workers.list_all():  # first start on an empty database: demo guides
            seed_demo_data(ctx.repos, ctx.clock())
        interpreter: ProfileInterpreter = (
            LiveProfileInterpreter(llm) if live else GuidedProfileInterpreter()
        )
        intake = IntakeService(
            IntakeRepository(owned_db),
            ctx.repos,
            ctx.roadmap,
            interpreter,
            ctx.clock,
            live=live,
        )
    if intake is None:
        msg = "An injected context also needs an intake service."
        raise ValueError(msg)
    service, context = intake, ctx
    if not service.live:
        context = replace(context, exams=ExamService(context.repos, context.clock, certify=False))
    platform = LearningPlatform(context)
    bookings = BookingService(context.repos, context.clock, platform.submit_review)
    knowledge = LocalKnowledge.load(include_drafts=include_drafts)
    journey = JourneyService(
        context.repos,
        context.sessions,
        context.catalogue,
        context.clock,
        practice=not service.live,
    )
    lock = RLock()
    access = AccountAccess(context, service, lock)
    web_settings = WebSettings.from_env()

    def with_audio_capabilities(state: dict[str, Any]) -> dict[str, Any]:
        return {
            **state,
            "voice_input_enabled": stt is not None,
            "voice_output_enabled": tts is not None,
        }

    @asynccontextmanager
    async def lifespan(_app: FastAPI) -> AsyncIterator[None]:
        yield
        if owned_db is not None:
            owned_db.close()

    app = FastAPI(title="SkillVoyageAI", lifespan=lifespan)

    @app.exception_handler(SkillVoyageError)
    async def application_error(_request: Request, exc: SkillVoyageError) -> JSONResponse:
        status = (
            401
            if isinstance(exc, AuthenticationError)
            else 403
            if isinstance(exc, AuthorizationError)
            else 404
            if isinstance(exc, NotFoundError)
            else 503
            if isinstance(exc, (LLMError, AudioError, ConfigurationError))
            else 400
        )
        detail = (
            "The language coach is temporarily unavailable. Your previous answers are saved. "
            "Please try again."
            if isinstance(exc, LLMError)
            else str(exc)
        )
        return JSONResponse(status_code=status, content={"detail": detail})

    @app.post("/onboarding")
    def start(body: OpeningPrompt, request: Request) -> dict[str, Any]:
        """Extract the opening intent and start worker discovery."""
        with lock:
            user = access.user(request)
            saved = context.repos.accounts.conversations(user.id)
            if saved and user.role != "admin":
                return with_audio_capabilities(service.get(saved[0]))
            state = service.start(body.prompt, body.language, worker_id=user.worker_id)
            context.repos.accounts.own_intake(user.id, state["id"])
            access.sync_worker(user, state)
            return with_audio_capabilities(state)

    @app.get("/onboarding/{conversation_id}")
    def resume(conversation_id: str) -> dict[str, Any]:
        """Resume profile discovery and its saved roadmap."""
        with lock:
            return with_audio_capabilities(service.get(conversation_id))

    @app.post("/onboarding/{conversation_id}/answers")
    def answer(conversation_id: str, body: InterviewAnswer, request: Request) -> dict[str, Any]:
        """Continue discovery or the provisional knowledge check."""
        with lock:
            state = service.reply(conversation_id, body.text, body.revision, body.language)
            access.sync_worker(access.user(request), state)
            return with_audio_capabilities(state)

    @app.get("/onboarding/{conversation_id}/prompt-audio")
    def onboarding_prompt_audio(conversation_id: str, revision: int = Query(ge=0)) -> Response:
        """Speak the current placement question in its target language."""
        speaker = tts
        if speaker is None:
            raise ConfigurationError("Speech playback is not configured.")
        with lock:
            state = service.get(conversation_id)
            if state["stage"] != "placement" or state["awaiting"] != "placement":
                raise ValidationError("There is no active placement question to play.")
            if state["revision"] != revision:
                raise ValidationError("This placement question has changed. Reload the page.")
            language = state["profile"]["language"]
            if language is None:
                raise ValidationError("This placement question has no target language.")
            latest = state["messages"][-1]
            if latest["role"] != "assistant":
                raise ValidationError("There is no active placement question to play.")
            text = latest["text"].rsplit("\n\n", 1)[-1].strip()
            clip = speaker.synthesize(text, TargetLanguage(language).value)
            return Response(
                content=clip.data,
                media_type=clip.mime_type,
                headers={"Cache-Control": "no-store"},
            )

    @app.post("/onboarding/{conversation_id}/voice-answers")
    async def onboarding_voice_answer(
        conversation_id: str,
        request: Request,
        revision: int = Query(ge=0),
        ui_language: Literal["en", "si"] = "en",
    ) -> dict[str, Any]:
        """Transcribe a spoken placement answer and continue the existing intake flow."""
        transcriber = stt
        if transcriber is None:
            raise ConfigurationError(
                "Voice answers need a configured Gemini or Groq speech-to-text provider."
            )
        media_type = request.headers.get("content-type", "").split(";", 1)[0].strip().lower()
        audio_format = _AUDIO_FORMATS.get(media_type)
        if audio_format is None:
            raise ValidationError("Use a WebM, Ogg, WAV, or MP3 voice recording.")
        audio_data = await request.body()
        if not audio_data:
            raise ValidationError("The voice recording is empty.")
        if len(audio_data) > _MAX_AUDIO_BYTES:
            raise ValidationError("Voice recordings must be 10 MB or smaller.")

        def transcribe_and_reply() -> dict[str, Any]:
            with lock:
                state = service.get(conversation_id)
                if state["stage"] != "placement" or state["awaiting"] != "placement":
                    raise ValidationError("Voice answers are currently available during placement.")
                language = state["profile"]["language"]
                if language is None:
                    raise ValidationError("Choose a target language before answering by voice.")
                transcript = transcriber.transcribe(
                    AudioClip(audio_data, audio_format),
                    TargetLanguage(language).value,
                )
                text = transcript.text.strip()
                if not text:
                    raise ValidationError(
                        "No speech was recognized. Try recording again or type your answer."
                    )
                if len(text) > 4000:
                    raise ValidationError("The recognized answer is too long. Please try again.")
                conversation = service.reply(
                    conversation_id,
                    text,
                    revision,
                    ui_language,
                )
                access.sync_worker(access.user(request), conversation)
                return {
                    "transcript": text,
                    "conversation": with_audio_capabilities(conversation),
                }

        return await run_in_threadpool(transcribe_and_reply)

    def ready_worker(conversation_id: str) -> tuple[dict[str, Any], int, TargetLanguage]:
        state = service.get(conversation_id)
        if state["stage"] != "ready" or not state["worker_id"] or not state["profile"]["language"]:
            msg = "Finish your discovery interview before opening your career roadmap."
            raise ValidationError(msg)
        return state, state["worker_id"], TargetLanguage(state["profile"]["language"])

    @app.get("/onboarding/{conversation_id}/journey")
    def learning_journey(conversation_id: str) -> dict[str, Any]:
        """Read level gates, selectable quests, assessments and career milestones."""
        with lock:
            _, worker_id, language = ready_worker(conversation_id)
            return journey.snapshot(worker_id, language)

    @app.post("/onboarding/{conversation_id}/coach")
    def coach(conversation_id: str, body: CoachQuestion) -> dict[str, Any]:
        """Ask a scoped agent to explain, recommend or add suitable extra practice."""
        with lock:
            state, worker_id, language = ready_worker(conversation_id)
            if not body.message.strip():
                raise ValidationError("Please enter a question for your coach.")
            response = run_learning_coach(
                context,
                journey,
                worker_id,
                language,
                state["profile"],
                state["coach_messages"],
                body.message.strip(),
                body.ui_language,
            )
            service.save_coaching(conversation_id, body.message.strip(), response["reply"])
            return response

    @app.post("/sessions")
    def start_session(body: SessionStart, request: Request) -> dict[str, Any]:
        """Start a selected available quest or assessment, or resume its open session."""
        with lock:
            access.auth.require_worker(access.user(request), body.worker_id)
            active = context.repos.sessions.open_for_worker(body.worker_id, body.language)
            if body.kind == "quest":
                item = journey.require_quest(body.worker_id, body.language, body.roadmap_item_id)
                existing = next((s for s in active if s.roadmap_item_id == item.id), None)
                if existing is None:
                    return asdict(platform.start_quest(body.worker_id, body.language, item.id))
            else:
                if body.level is None:
                    raise ValidationError("Choose the level for your assessment.")
                journey.require_exam(body.worker_id, body.language, body.level)
                existing = next(
                    (s for s in active if s.kind is SessionKind.EXAM and s.level == body.level),
                    None,
                )
                if existing is None:
                    return asdict(platform.start_exam(body.worker_id, body.language, body.level))
            turns = context.sessions.turns(existing.id)
            last_line = turns[-1].text if turns and turns[-1].speaker is Speaker.AGENT else None
            return asdict(TurnOutcome(existing.id, existing.status, last_line))

    @app.get("/sessions/{session_id}")
    def get_session(session_id: int) -> dict[str, Any]:
        """Read the persisted practice conversation."""
        with lock:
            return {
                "session": asdict(context.sessions.get(session_id)),
                "turns": [asdict(turn) for turn in context.sessions.turns(session_id)],
                "mode": "live" if service.live else "guided",
                "voice_input_enabled": stt is not None,
                "voice_output_enabled": tts is not None,
            }

    @app.post("/sessions/{session_id}/answers")
    def session_answer(session_id: int, body: SessionAnswer) -> dict[str, Any]:
        """Let the speaking partner and speech coach respond to the worker."""
        with lock:
            session = context.sessions.get(session_id)
            if session.kind is SessionKind.EXAM and body.elapsed_seconds is None:
                raise ValidationError("Assessment answers must include their elapsed time.")
            return asdict(
                platform.reply(
                    session_id,
                    body.text,
                    body.elapsed_seconds,
                    feedback_language=_FEEDBACK_LANGUAGES[body.ui_language],
                )
            )

    @app.post("/sessions/{session_id}/voice-answers")
    async def session_voice_answer(
        session_id: int,
        request: Request,
        ui_language: Literal["en", "si"] = "en",
    ) -> dict[str, Any]:
        """Transcribe a practice recording, then pass its text through the existing platform."""
        transcriber = stt
        if transcriber is None:
            raise ConfigurationError(
                "Voice answers need a configured Gemini or Groq speech-to-text provider."
            )
        media_type = request.headers.get("content-type", "").split(";", 1)[0].strip().lower()
        audio_format = _AUDIO_FORMATS.get(media_type)
        if audio_format is None:
            raise ValidationError("Use a WebM, Ogg, WAV, or MP3 voice recording.")
        audio_data = await request.body()
        if not audio_data:
            raise ValidationError("The voice recording is empty.")
        if len(audio_data) > _MAX_AUDIO_BYTES:
            raise ValidationError("Voice recordings must be 10 MB or smaller.")

        def transcribe_and_reply() -> dict[str, Any]:
            with lock:
                session = context.sessions.get(session_id)
                if session.kind is not SessionKind.QUEST:
                    raise ValidationError(
                        "Voice answers are currently available in practice quests only."
                    )
                transcript = transcriber.transcribe(
                    AudioClip(audio_data, audio_format),
                    session.language.value if session.language else None,
                )
                text = transcript.text.strip()
                if not text:
                    raise ValidationError(
                        "No speech was recognized. Try recording again or type your answer."
                    )
                if len(text) > 4000:
                    raise ValidationError("The recognized answer is too long. Please try again.")
                return {
                    "transcript": text,
                    "outcome": asdict(
                        platform.reply(
                            session_id,
                            text,
                            feedback_language=_FEEDBACK_LANGUAGES[ui_language],
                        )
                    ),
                }

        return await run_in_threadpool(transcribe_and_reply)

    @app.get("/sessions/{session_id}/turns/{turn_index}/audio")
    def session_turn_audio(session_id: int, turn_index: int) -> Response:
        """Speak an agent's saved line aloud in the session's target language."""
        speaker = tts
        if speaker is None:
            raise ConfigurationError("Speech playback is not configured.")
        with lock:
            session = context.sessions.get(session_id)
            turns = context.sessions.turns(session_id)
            turn = next((item for item in turns if item.index == turn_index), None)
            if turn is None:
                raise NotFoundError(f"Turn {turn_index} not found in session {session_id}.")
            if turn.speaker is not Speaker.AGENT:
                raise ValidationError("Only the customer's lines can be played aloud.")
            if session.language is None:
                raise ValidationError("This session has no target language for speech playback.")
            clip = speaker.synthesize(turn.text, session.language.value)
            return Response(
                content=clip.data,
                media_type=clip.mime_type,
                headers={"Cache-Control": "private, max-age=3600"},
            )

    @app.get("/search")
    def search(
        language: TargetLanguage, town: str | None = None, verified_only: bool = True
    ) -> list[dict[str, Any]]:
        """Keep the existing tourist route compatible with the shared ranking service."""
        with lock:
            ranked = context.ranking.rank(language, town)
            results = [
                {
                    "worker_id": item.worker.id,
                    "name": item.worker.name,
                    "job": item.worker.job.value,
                    "job_description": item.worker.job_description,
                    "town": item.worker.town,
                    "verified_level": item.verified_level,
                    "verification_source": badge.source
                    if (
                        badge := context.repos.badges.highest_active_badge(
                            item.worker.id, language, context.clock()
                        )
                    )
                    else None,
                    "score": item.score,
                    "strengths": item.worker.strengths,
                    "strengths_status": "confirmed"
                    if item.worker.strengths_confirmed
                    else "self-described",
                }
                for item in ranked
                if context.repos.accounts.public_worker(item.worker.id)
            ]
            if not verified_only:
                ranked_ids = {item.worker.id for item in ranked}
                for worker in context.repos.workers.list_all():
                    if worker.id in ranked_ids or not context.repos.accounts.public_worker(
                        worker.id
                    ):
                        continue
                    if town and worker.town.casefold() != town.casefold():
                        continue
                    results.append(
                        {
                            "worker_id": worker.id,
                            "name": worker.name,
                            "job": worker.job.value,
                            "job_description": worker.job_description,
                            "town": worker.town,
                            "verified_level": 0,
                            "score": 0,
                            "strengths": worker.strengths,
                            "strengths_status": "self-described",
                        }
                    )
            return results

    @app.get("/workers")
    def list_workers() -> list[dict[str, Any]]:
        """Workers for the demo picker and the tourist directory."""
        with lock:
            return [
                {
                    "id": w.id,
                    "name": w.name,
                    "job": w.job.value,
                    "job_description": w.job_description,
                    "town": w.town,
                }
                for w in context.repos.workers.list_all()
                if context.repos.accounts.public_worker(w.id)
            ]

    @app.get("/workers/{worker_id}/state")
    def worker_state(
        worker_id: int, language: TargetLanguage = TargetLanguage.GERMAN
    ) -> dict[str, Any]:
        """A worker's roadmap for one language, and their active badges."""
        with lock:
            worker = context.repos.workers.get(worker_id)
            if not context.repos.accounts.public_worker(worker_id):
                raise NotFoundError("This guide profile is not available.")
            return {
                "worker": {
                    "id": worker.id,
                    "name": worker.name,
                    "job": worker.job.value,
                    "job_description": worker.job_description,
                    "town": worker.town,
                },
                "roadmap": [],
                "bio": context.repos.accounts.public_bio(worker_id),
                "strengths": worker.strengths,
                "strengths_status": "confirmed" if worker.strengths_confirmed else "self-described",
                "badges": [
                    {
                        "language": b.language.value,
                        "level": int(b.level),
                        "score": b.score,
                        "source": b.source,
                        "expires": b.expires_on.isoformat(),
                    }
                    for b in context.repos.badges.list_for_worker(worker_id)
                    if b.is_active(context.clock())
                ],
            }

    def _booking_view(booking: BookingRequest) -> dict[str, Any]:
        guide = context.repos.workers.get(booking.worker_id)
        return {
            "id": booking.id,
            "worker_id": booking.worker_id,
            "worker_name": guide.name,
            "worker_job": guide.job_description or guide.job.value,
            "worker_town": guide.town,
            "tourist_name": booking.tourist_name,
            "language": booking.language.value,
            "message": booking.message,
            "status": booking.status.value,
            "requested_on": booking.requested_on.isoformat(),
            "decided_on": booking.decided_on.isoformat() if booking.decided_on else None,
            "completed_on": booking.completed_on.isoformat() if booking.completed_on else None,
            "reviewed": booking.reviewed,
        }

    @app.post("/bookings")
    def request_booking(body: BookingRequestBody, request: Request) -> dict[str, Any]:
        """A tourist asks a guide for a trip. The guide must still approve it."""
        with lock:
            user = access.auth.require(access.user(request), "tourist")
            if not context.repos.accounts.public_worker(
                body.worker_id
            ) or not context.repos.badges.highest_active_level(
                body.worker_id, body.language, context.clock()
            ):
                raise ValidationError(
                    "This guide is not available for verified bookings in this language."
                )
            booking = bookings.request(
                body.worker_id, user.name, body.language, body.message, tourist_account_id=user.id
            )
            return _booking_view(booking)

    @app.get("/bookings/{booking_id}")
    def get_booking(booking_id: int) -> dict[str, Any]:
        """One booking, as the tourist sees it."""
        with lock:
            return _booking_view(bookings.get(booking_id))

    @app.get("/workers/{worker_id}/bookings")
    def guide_inbox(worker_id: int) -> list[dict[str, Any]]:
        """A guide's requests, newest first."""
        with lock:
            return [_booking_view(b) for b in bookings.for_guide(worker_id)]

    @app.get("/account/bookings")
    def account_bookings(request: Request) -> list[dict[str, Any]]:
        """Read current and historical trips owned by the signed-in account."""
        with lock:
            user = access.user(request)
            rows = (
                context.repos.booking_requests.list_for_worker(user.worker_id)
                if user.role == "guide" and user.worker_id
                else context.repos.booking_requests.list_all()
                if user.role == "admin"
                else context.repos.booking_requests.list_for_tourist(user.id)
            )
            return [_booking_view(b) for b in rows]

    @app.get("/admin/workers")
    def admin_workers() -> list[dict[str, Any]]:
        """Include legacy workers so an admin can link their existing guide accounts."""
        with lock:
            return [asdict(worker) for worker in context.repos.workers.list_all()]

    @app.get("/admin/bookings")
    def admin_bookings() -> list[dict[str, Any]]:
        """Read booking activity for administration."""
        with lock:
            return [_booking_view(b) for b in context.repos.booking_requests.list_all()]

    @app.post("/bookings/{booking_id}/respond")
    def respond_booking(booking_id: int, body: GuideAnswer, request: Request) -> dict[str, Any]:
        """The guide accepts or declines. Nothing is accepted automatically."""
        with lock:
            access.auth.require_worker(access.user(request), body.worker_id)
            return _booking_view(bookings.respond(booking_id, body.worker_id, body.accept))

    @app.post("/bookings/{booking_id}/complete")
    def complete_booking(booking_id: int, body: GuideIdentity, request: Request) -> dict[str, Any]:
        """The guide marks an accepted trip as completed; only then can the tourist review it."""
        with lock:
            access.auth.require_worker(access.user(request), body.worker_id)
            return _booking_view(bookings.complete(booking_id, body.worker_id))

    @app.post("/reviews")
    def review(body: ReviewBody, request: Request) -> dict[str, str]:
        """Review a completed trip once; the Coach Planner then reacts to the feedback."""
        with lock:
            user = access.user(request)
            booking = bookings.get(body.booking_id)
            if user.role != "admin" and booking.tourist_account_id != user.id:
                raise AuthorizationError("You can review only your own completed trips.")
            return {"summary": bookings.review(body.booking_id, body.rating, body.comment)}

    @app.get("/knowledge/routes")
    def knowledge_routes() -> list[dict[str, Any]]:
        """Routes customers may see: verified ones, plus drafts only in demo mode."""
        return knowledge.routes()

    @app.get("/knowledge/etiquette")
    def knowledge_etiquette() -> list[str]:
        """Etiquette tips for visitors."""
        return knowledge.etiquette()

    @app.post("/assistant")
    def assistant(body: AssistantQuestion) -> dict[str, Any]:
        """Answer from verified local knowledge: retrieve first, then compose with a live model."""
        with lock:
            result = assistant_answer(body.message, knowledge, context.llm if live else None, live)
        shown = [r for r in knowledge.routes() if r["id"] in result.route_ids]
        return {
            "reply": result.reply,
            "routes": shown,
            "mode": "live" if live else "guided",
        }

    @app.get("/health")
    def health() -> dict[str, str]:
        """Expose readiness without disclosing provider details or credentials."""
        return {"status": "ok", "mode": "live" if service.live else "guided"}

    install_account_routes(app, access, web_settings)
    # Wrap authentication responses as well, so a separate allowed frontend can read 401/403.
    app.add_middleware(
        CORSMiddleware,
        allow_origins=list(web_settings.allowed_origins),
        allow_credentials=True,
        allow_methods=["GET", "POST"],
        allow_headers=["Content-Type", "X-SkillVoyage-Request"],
    )
    return app
