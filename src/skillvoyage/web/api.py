"""Local HTTP API connecting the React interview to shared memory and learning agents."""

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from dataclasses import asdict
from threading import RLock
from typing import Any

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from pydantic import BaseModel, Field

from skillvoyage.agents import AppContext
from skillvoyage.agents.intake_profiler import GuidedProfileInterpreter, LiveProfileInterpreter
from skillvoyage.config import Settings
from skillvoyage.domain.intake import ProfileInterpreter
from skillvoyage.domain.models import TargetLanguage
from skillvoyage.errors import LLMError, NotFoundError, SkillVoyageError, ValidationError
from skillvoyage.llm.factory import build_llm
from skillvoyage.llm.stub import StubLLM
from skillvoyage.orchestrator import LearningPlatform
from skillvoyage.services.intake import IntakeService
from skillvoyage.storage.database import Database
from skillvoyage.storage.intake import IntakeRepository
from skillvoyage.tuning import Tuning


class OpeningPrompt(BaseModel):
    """The home page's only required input."""

    prompt: str = Field(min_length=1, max_length=4000)


class InterviewAnswer(BaseModel):
    """A worker answer tied to the revision the user actually saw."""

    text: str = Field(min_length=1, max_length=4000)
    revision: int = Field(ge=0)


class SessionStart(BaseModel):
    """Start a learning quest once a profile and roadmap exist."""

    worker_id: int
    language: TargetLanguage
    kind: str = "quest"


class SessionAnswer(BaseModel):
    """One answer to a practice conversation."""

    text: str = Field(min_length=1, max_length=4000)


def create_api(
    ctx: AppContext | None = None,
    intake: IntakeService | None = None,
) -> FastAPI:
    """Build the local API; tests inject offline dependencies and an in-memory database."""
    owned_db: Database | None = None
    live = False
    if ctx is None:
        settings = Settings.from_env()
        live = bool(settings.providers)
        llm = build_llm(settings) if live else StubLLM()
        owned_db = Database(settings.db_path, check_same_thread=False)
        ctx = AppContext.create(llm, owned_db, tuning=Tuning.load(settings.tuning_path))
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
    platform = LearningPlatform(context)
    lock = RLock()

    @asynccontextmanager
    async def lifespan(_app: FastAPI) -> AsyncIterator[None]:
        yield
        if owned_db is not None:
            owned_db.close()

    app = FastAPI(title="SkillVoyageAI", lifespan=lifespan)
    app.add_middleware(
        CORSMiddleware,
        allow_origins=["http://localhost:5173", "http://127.0.0.1:5173"],
        allow_methods=["GET", "POST"],
        allow_headers=["Content-Type"],
    )

    @app.exception_handler(SkillVoyageError)
    async def application_error(_request: Request, exc: SkillVoyageError) -> JSONResponse:
        status = (
            404 if isinstance(exc, NotFoundError) else 503 if isinstance(exc, LLMError) else 400
        )
        detail = (
            "The language coach is temporarily unavailable. Your previous answers are saved. "
            "Please try again."
            if isinstance(exc, LLMError)
            else str(exc)
        )
        return JSONResponse(status_code=status, content={"detail": detail})

    @app.post("/onboarding")
    def start(body: OpeningPrompt) -> dict[str, Any]:
        """Extract the opening intent and start worker discovery."""
        with lock:
            return service.start(body.prompt)

    @app.get("/onboarding/{conversation_id}")
    def resume(conversation_id: str) -> dict[str, Any]:
        """Resume profile discovery and its saved roadmap."""
        with lock:
            return service.get(conversation_id)

    @app.post("/onboarding/{conversation_id}/answers")
    def answer(conversation_id: str, body: InterviewAnswer) -> dict[str, Any]:
        """Continue discovery or the provisional knowledge check."""
        with lock:
            return service.reply(conversation_id, body.text, body.revision)

    @app.post("/sessions")
    def start_session(body: SessionStart) -> dict[str, Any]:
        """Start the next quest from the generated roadmap."""
        if body.kind != "quest":
            msg = "This endpoint currently starts practice quests only."
            raise ValidationError(msg)
        with lock:
            return asdict(platform.start_quest(body.worker_id, body.language))

    @app.get("/sessions/{session_id}")
    def get_session(session_id: int) -> dict[str, Any]:
        """Read the persisted practice conversation."""
        with lock:
            return {
                "session": asdict(context.sessions.get(session_id)),
                "turns": [asdict(turn) for turn in context.sessions.turns(session_id)],
                "mode": "live" if service.live else "guided",
            }

    @app.post("/sessions/{session_id}/answers")
    def session_answer(session_id: int, body: SessionAnswer) -> dict[str, Any]:
        """Let the speaking partner and speech coach respond to the worker."""
        with lock:
            return asdict(platform.reply(session_id, body.text))

    @app.get("/search")
    def search(language: TargetLanguage, town: str | None = None) -> list[dict[str, Any]]:
        """Keep the existing tourist route compatible with the shared ranking service."""
        with lock:
            return [
                {
                    "worker_id": item.worker.id,
                    "name": item.worker.name,
                    "job": item.worker.job,
                    "town": item.worker.town,
                    "verified_level": item.verified_level,
                    "score": item.score,
                    "strengths": item.worker.strengths,
                    "strengths_status": "confirmed"
                    if item.worker.strengths_confirmed
                    else "self-described",
                }
                for item in context.ranking.rank(language, town)
            ]

    @app.get("/health")
    def health() -> dict[str, str]:
        """Expose readiness without disclosing provider details or credentials."""
        return {"status": "ok", "mode": "live" if service.live else "guided"}

    return app
