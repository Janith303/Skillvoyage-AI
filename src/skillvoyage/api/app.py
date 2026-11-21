"""HTTP API for the React frontend.

It is deliberately thin: every route calls the same platform the offline demo uses, so the rules
(turn order, exam limits, pass mark, badges, ranking) stay in one place. A lock serialises calls
because the in-memory database is shared by all requests.
"""

import logging
import threading
from typing import Annotated, Any

from fastapi import FastAPI, Query, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from skillvoyage.api import serializers as ser
from skillvoyage.api.schemas import AnswerBody, LanguageCode, ReviewBody, StartSessionBody
from skillvoyage.domain.models import SpeakingLevel, TargetLanguage
from skillvoyage.errors import (
    AgentLoopError,
    AudioError,
    ConfigurationError,
    LLMError,
    NotFoundError,
    SkillVoyageError,
    ValidationError,
)
from skillvoyage.web.state import AppState, build_state, live_available

_LOG = logging.getLogger(__name__)
CORS_ORIGINS = ["http://localhost:5173", "http://127.0.0.1:5173"]
_EXAM_DEFAULT_LEVEL = SpeakingLevel.HELPER
_AI_DOWN = "The AI service is unavailable right now. Please try again shortly."


def _service_state(use_live: bool | None) -> AppState:
    live = live_available() if use_live is None else use_live
    try:
        return build_state(use_live=live)
    except ConfigurationError:
        _LOG.warning("No usable provider key; serving the offline stub model.")
        return build_state(use_live=False)


def create_app(*, use_live: bool | None = None) -> FastAPI:
    """Build the API. ``use_live=None`` means live when a provider key is set in ``.env``."""
    state = _service_state(use_live)
    lock = threading.Lock()
    app = FastAPI(title="SkillVoyage AI API", version="0.1.0")
    app.add_middleware(
        CORSMiddleware,
        allow_origins=CORS_ORIGINS,
        allow_methods=["GET", "POST"],
        allow_headers=["Content-Type"],
    )

    @app.exception_handler(SkillVoyageError)
    async def _domain_error(_request: Request, exc: SkillVoyageError) -> JSONResponse:
        if isinstance(exc, NotFoundError):
            return JSONResponse(status_code=404, content={"detail": str(exc)})
        if isinstance(exc, ValidationError):
            return JSONResponse(status_code=400, content={"detail": str(exc)})
        if isinstance(exc, (LLMError, AgentLoopError, AudioError)):
            _LOG.error("AI service failure: %s", exc)
            return JSONResponse(status_code=503, content={"detail": _AI_DOWN})
        _LOG.exception("Unexpected platform error")
        return JSONResponse(status_code=500, content={"detail": "Something went wrong."})

    @app.exception_handler(RequestValidationError)
    async def _bad_request(_request: Request, exc: RequestValidationError) -> JSONResponse:
        first = exc.errors()[0] if exc.errors() else {}
        field = ".".join(str(part) for part in first.get("loc", ()) if part != "body")
        message = f"Check the value of '{field}'." if field else "The request is not valid."
        return JSONResponse(status_code=400, content={"detail": message})

    @app.get("/health")
    def health() -> dict[str, Any]:
        return {"ok": True, "live": state.live}

    @app.get("/workers")
    def list_workers() -> list[dict[str, Any]]:
        with lock:
            return [ser.worker_json(w) for w in state.ctx.repos.workers.list_all()]

    @app.get("/workers/{worker_id}/state")
    def worker_state(
        worker_id: int, language: Annotated[LanguageCode, Query()] = "de"
    ) -> dict[str, Any]:
        with lock:
            worker = state.ctx.repos.workers.get(worker_id)
            return {
                "worker": ser.worker_json(worker),
                "roadmap": state.ctx.roadmap.summary(worker_id, TargetLanguage(language)),
                "badges": [
                    ser.badge_json(b) for b in state.ctx.repos.badges.list_for_worker(worker_id)
                ],
            }

    @app.post("/sessions")
    def start_session(body: StartSessionBody) -> dict[str, Any]:
        with lock:
            if body.kind == "interview":
                outcome = state.platform.start_interview(body.worker_id)
            else:
                if body.language is None:
                    raise ValidationError("Choose a language for this session.")
                language = TargetLanguage(body.language)
                if body.kind == "placement":
                    outcome = state.platform.start_placement(body.worker_id, language)
                elif body.kind == "quest":
                    outcome = state.platform.start_quest(body.worker_id, language)
                else:
                    level = (
                        SpeakingLevel(body.level) if body.level is not None else _EXAM_DEFAULT_LEVEL
                    )
                    outcome = state.platform.start_exam(body.worker_id, language, level)
            return ser.outcome_json(outcome)

    @app.get("/sessions/{session_id}")
    def get_session(session_id: int) -> dict[str, Any]:
        with lock:
            session = state.ctx.sessions.get(session_id)
            turns = state.ctx.sessions.turns(session_id)
            return {
                "session": ser.session_json(session),
                "turns": [ser.turn_json(t) for t in turns],
            }

    @app.post("/sessions/{session_id}/answers")
    def answer(session_id: int, body: AnswerBody) -> dict[str, Any]:
        with lock:
            outcome = state.platform.reply(session_id, body.text, body.elapsed_seconds)
            return ser.outcome_json(outcome)

    @app.get("/search")
    def search(
        language: Annotated[LanguageCode, Query()] = "de",
        town: Annotated[str | None, Query(max_length=80)] = None,
    ) -> list[dict[str, Any]]:
        with lock:
            ranked = state.ctx.ranking.rank(TargetLanguage(language), town or None)
            return [ser.search_json(r) for r in ranked]

    @app.post("/reviews")
    def review(body: ReviewBody) -> dict[str, str]:
        with lock:
            summary = state.platform.submit_review(
                body.worker_id, TargetLanguage(body.language), body.rating, body.comment
            )
        return {"summary": summary}

    app.state.skillvoyage = state
    return app
