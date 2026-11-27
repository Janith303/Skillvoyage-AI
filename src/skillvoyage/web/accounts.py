"""Shared account routes and ownership checks for both browser applications."""

from collections.abc import Callable
from dataclasses import asdict
from functools import wraps
from threading import RLock
from typing import Any, Literal, ParamSpec, TypeVar
from urllib.parse import urlsplit

from fastapi import FastAPI, Request, Response
from fastapi.responses import JSONResponse
from pydantic import BaseModel, Field
from starlette.concurrency import run_in_threadpool
from starlette.middleware.base import RequestResponseEndpoint

from skillvoyage.agents import AppContext
from skillvoyage.config import WebSettings
from skillvoyage.domain.accounts import Account, Administrator
from skillvoyage.domain.models import JobType, SpeakingLevel, TargetLanguage
from skillvoyage.errors import (
    AuthenticationError,
    AuthorizationError,
    NotFoundError,
    SkillVoyageError,
    ValidationError,
)
from skillvoyage.services.accounts import SESSION_SECONDS, AccountService
from skillvoyage.services.admin_auth import ADMIN_SESSION_SECONDS, AdminAuthentication
from skillvoyage.services.directory import GuideDirectory
from skillvoyage.services.guide_admin import GuideAdministration
from skillvoyage.services.intake import IntakeService

COOKIE_NAME = "skillvoyage_session"
ADMIN_COOKIE_NAME = "skillvoyage_admin_session"
_P = ParamSpec("_P")
_R = TypeVar("_R")


class SignupBody(BaseModel):
    """Public signup cannot create or claim an administrator or existing worker."""

    email: str = Field(max_length=254)
    name: str = Field(min_length=1, max_length=60)
    password: str = Field(min_length=10, max_length=128)
    role: Literal["tourist", "guide"] = "tourist"


class LoginBody(BaseModel):
    """The selected portal must match the existing account's role."""

    email: str = Field(max_length=254)
    password: str = Field(max_length=128)
    role: Literal["tourist", "guide"] = "tourist"


class AdminLoginBody(BaseModel):
    """Console-only username/password sign-in; there is no administrator signup."""

    username: str = Field(min_length=1, max_length=80)
    password: str = Field(min_length=1, max_length=128)


class ProfileBody(BaseModel):
    """Private contact fields and a public guide biography."""

    name: str = Field(min_length=1, max_length=60)
    phone: str = Field(default="", max_length=40)
    country: str = Field(default="", max_length=80)
    bio: str = Field(default="", max_length=1000)


class AccountControl(BaseModel):
    """An administrator can suspend access and moderate directory visibility."""

    enabled: bool
    listed: bool


class WorkerLink(BaseModel):
    """Link an existing guide only after an administrator has checked their identity."""

    worker_id: int = Field(gt=0)


class GuideVerificationChange(BaseModel):
    """An explicit admin override, with a reason and a bounded validity period."""

    language: TargetLanguage
    level: SpeakingLevel | None = None
    reason: str = Field(min_length=1, max_length=500)
    validity_days: int = Field(default=365, ge=1, le=365)


class GuideActivation(GuideVerificationChange):
    """Complete a registered guide's work profile and approve their language level."""

    town: str = Field(min_length=1, max_length=80)
    job: JobType = JobType.GUIDE
    level: SpeakingLevel = SpeakingLevel.HELPER


def _resource_id(value: str) -> int:
    try:
        return int(value)
    except ValueError as exc:
        raise NotFoundError("This resource could not be found.") from exc


class AccountAccess:
    """Centralize HTTP authorization while leaving learning and booking rules in services."""

    def __init__(
        self, context: AppContext, intake: IntakeService, lock: RLock, settings: WebSettings
    ) -> None:
        self.context, self.intake = context, intake
        self.auth = AccountService(context.repos.accounts)
        self.admin_auth = AdminAuthentication(context.repos, settings)
        self.directory = GuideDirectory(context.repos, context.clock)
        self._lock = lock

    def serialized(self, function: Callable[_P, _R]) -> Callable[_P, _R]:
        """Serialize identity reads and writes on the API's shared SQLite connection."""

        @wraps(function)
        def wrapped(*args: _P.args, **kwargs: _P.kwargs) -> _R:
            with self._lock:
                return function(*args, **kwargs)

        return wrapped

    def check_request(self, request: Request) -> None:
        """Check one request under the shared database lock."""
        with self._lock:
            self.guard(request)

    def user(self, request: Request) -> Account:
        """Read a fresh identity so suspended accounts cannot use a previous request's state."""
        return self.auth.require(self.auth.current(request.cookies.get(COOKIE_NAME)))

    def operator(self, request: Request) -> Administrator:
        """Read the independent console identity; a normal user cookie never qualifies."""
        return self.admin_auth.require(
            self.admin_auth.current(request.cookies.get(ADMIN_COOKIE_NAME))
        )

    def sync_worker(self, account: Account, state: dict[str, Any]) -> None:
        """Link completed discovery to its account, retaining one shared public worker identity."""
        worker_id = state.get("worker_id")
        if worker_id and account.role == "guide":
            self.context.repos.accounts.link_worker(account.id, int(worker_id))

    def profile(self, account: Account) -> dict[str, Any]:
        """Return the owner's account, learning links and verification details."""
        repos = self.context.repos
        conversations = [self.intake.get(cid) for cid in repos.accounts.conversations(account.id)]
        badges = repos.badges.list_for_worker(account.worker_id) if account.worker_id else []
        active = [badge for badge in badges if badge.is_active(self.context.clock())]
        public = bool(account.worker_id and self.directory.visible(account.worker_id))
        worker = repos.workers.get(account.worker_id) if account.worker_id else None
        return {
            "user": asdict(account),
            "conversations": [
                {"id": item["id"], "stage": item["stage"], "language": item["profile"]["language"]}
                for item in conversations
            ],
            "worker": asdict(worker) if worker else None,
            "badges": [asdict(badge) for badge in active],
            "verification": "verified" if active else "in_training" if worker else "not_started",
            "publicly_listed": public,
            "minimum_public_level": 2,
            "reviews": [asdict(review) for review in repos.reviews.list_for_worker(worker.id)]
            if worker
            else [],
        }

    def guard(self, request: Request) -> None:
        """Check ownership of private data even when IDs are manually changed in a request."""
        path = request.url.path.strip("/").split("/")
        user = self.auth.current(request.cookies.get(COOKIE_NAME))
        if path[0] == "admin":
            if len(path) > 1 and path[1] == "auth":
                return
            if self.admin_auth.current(request.cookies.get(ADMIN_COOKIE_NAME)) is None and user:
                raise AuthorizationError("Use the separate administrator console to continue.")
            self.operator(request)
        elif path[0] in ("account",):
            self.auth.require(user)
        elif path[0] == "onboarding":
            self.auth.require(user, "guide")
            if len(path) > 1:
                self.auth.require_intake(user, path[1])
        elif path[0] == "sessions":
            self.auth.require(user, "guide")
            if len(path) > 1:
                session = self.context.sessions.get(_resource_id(path[1]))
                self.auth.require_worker(user, session.worker_id)
        elif path[0] == "bookings":
            actor = self.auth.require(user)
            if len(path) > 1:
                booking = self.context.repos.booking_requests.get(_resource_id(path[1]))
                if not (
                    (actor.role == "tourist" and booking.tourist_account_id == actor.id)
                    or (actor.role == "guide" and booking.worker_id == actor.worker_id)
                ):
                    raise AuthorizationError("This trip belongs to another account.")
        elif len(path) == 3 and path[0] == "workers" and path[2] == "bookings":
            self.auth.require_worker(user, _resource_id(path[1]))
        elif path[0] == "reviews":
            self.auth.require(user, "tourist")


def install_account_routes(app: FastAPI, access: AccountAccess, settings: WebSettings) -> None:
    """Install cookie sessions, CSRF protection, profiles and administrator account controls."""
    auth = access.auth
    guide_admin = GuideAdministration(access.context.repos, access.context.clock)

    @app.post("/admin/auth/login")
    @access.serialized
    def admin_login(body: AdminLoginBody, request: Request, response: Response) -> dict[str, Any]:
        operator = access.admin_auth.login(
            body.username, body.password, request.client.host if request.client else "local"
        )
        access.admin_auth.logout(request.cookies.get(ADMIN_COOKIE_NAME))
        response.set_cookie(
            ADMIN_COOKIE_NAME,
            access.admin_auth.issue(operator),
            max_age=ADMIN_SESSION_SECONDS,
            httponly=True,
            secure=settings.secure_cookies,
            samesite="lax",
            path="/",
        )
        return {"administrator": asdict(operator)}

    @app.get("/admin/auth/me")
    @access.serialized
    def admin_me(request: Request) -> dict[str, Any]:
        operator = access.admin_auth.current(request.cookies.get(ADMIN_COOKIE_NAME))
        return {"administrator": asdict(operator) if operator else None}

    @app.post("/admin/auth/logout")
    @access.serialized
    def admin_logout(request: Request, response: Response) -> dict[str, bool]:
        access.admin_auth.logout(request.cookies.get(ADMIN_COOKIE_NAME))
        response.delete_cookie(ADMIN_COOKIE_NAME, path="/")
        return {"ok": True}

    @app.get("/admin/overview")
    @access.serialized
    def overview() -> dict[str, int]:
        return access.context.repos.administrators.summary(access.context.clock())

    @app.get("/admin/sessions")
    @access.serialized
    def learning_sessions() -> list[dict[str, Any]]:
        return [
            {
                **asdict(session),
                "worker_name": access.context.repos.workers.get(session.worker_id).name,
            }
            for session in access.context.repos.sessions.list_recent()
        ]

    @app.get("/admin/sessions/{session_id}")
    @access.serialized
    def learning_session(session_id: int) -> dict[str, Any]:
        return {
            "session": asdict(access.context.sessions.get(session_id)),
            "turns": [asdict(turn) for turn in access.context.sessions.turns(session_id)],
        }

    @app.get("/admin/reviews")
    @access.serialized
    def reviews() -> list[dict[str, Any]]:
        return access.context.repos.administrators.reviews()

    @app.get("/admin/journeys/{conversation_id}")
    @access.serialized
    def learning_journey(conversation_id: str) -> dict[str, Any]:
        return access.intake.get(conversation_id)

    @app.get("/admin/guides")
    @access.serialized
    def guides(request: Request) -> list[dict[str, Any]]:
        return guide_admin.list_guides(access.operator(request))

    @app.post("/admin/guides/{worker_id}/verification")
    @access.serialized
    def guide_verification(
        worker_id: int, body: GuideVerificationChange, request: Request
    ) -> dict[str, Any]:
        return guide_admin.adjust(
            access.operator(request),
            worker_id,
            body.language,
            body.level,
            body.reason,
            body.validity_days,
        )

    @app.post("/admin/accounts/{account_id}/activate-guide")
    @access.serialized
    def activate_guide(account_id: int, body: GuideActivation, request: Request) -> dict[str, Any]:
        return guide_admin.activate(
            access.operator(request),
            account_id,
            body.job,
            body.town,
            body.language,
            body.level,
            body.reason,
            body.validity_days,
        )

    @app.middleware("http")
    async def protect(request: Request, call_next: RequestResponseEndpoint) -> Response:
        try:
            if request.method not in ("GET", "HEAD", "OPTIONS"):
                # A cross-origin form cannot set this header. Never infer trust from Host headers.
                origin = request.headers.get("origin")
                origin_parts = urlsplit(origin or "")
                same_origin = origin_parts.netloc == request.headers.get("host") and (
                    origin_parts.scheme == request.url.scheme
                )
                if request.headers.get("x-skillvoyage-request") != "1" or (
                    origin
                    and origin not in (*settings.allowed_origins, *settings.admin_origins)
                    and not same_origin
                ):
                    raise AuthorizationError("This request did not come from the application.")
            if request.method != "OPTIONS":
                # All API access uses the app's shared lock, including identity/ownership reads.
                await run_in_threadpool(access.check_request, request)
        except SkillVoyageError as exc:
            status = (
                401
                if isinstance(exc, AuthenticationError)
                else 403
                if isinstance(exc, AuthorizationError)
                else 404
                if isinstance(exc, NotFoundError)
                else 400
            )
            return JSONResponse({"detail": str(exc)}, status_code=status)
        response = await call_next(request)
        if request.url.path.startswith(
            ("/auth", "/account", "/admin", "/bookings", "/onboarding", "/sessions")
        ):
            response.headers["Cache-Control"] = "no-store"
        return response

    def cookie(response: Response, account: Account, request: Request) -> None:
        auth.logout(request.cookies.get(COOKIE_NAME))
        response.set_cookie(
            COOKIE_NAME,
            auth.issue(account),
            max_age=SESSION_SECONDS,
            httponly=True,
            secure=settings.secure_cookies,
            samesite="lax",
            path="/",
        )
        response.headers["Cache-Control"] = "no-store"

    @app.post("/auth/signup")
    @access.serialized
    def signup(body: SignupBody, response: Response, request: Request) -> dict[str, Any]:
        account = auth.register(body.email, body.name, body.password, body.role)
        cookie(response, account, request)
        return {"user": asdict(account)}

    @app.post("/auth/login")
    @access.serialized
    def login(body: LoginBody, response: Response, request: Request) -> dict[str, Any]:
        account = auth.login(
            body.email, body.password, request.client.host if request.client else "local", body.role
        )
        cookie(response, account, request)
        return {"user": asdict(account)}

    @app.get("/auth/me")
    @access.serialized
    def me(request: Request, response: Response) -> dict[str, Any]:
        account = auth.current(request.cookies.get(COOKIE_NAME))
        response.headers["Cache-Control"] = "no-store"
        return {"user": asdict(account) if account else None}

    @app.post("/auth/logout")
    @access.serialized
    def logout(request: Request, response: Response) -> dict[str, bool]:
        auth.logout(request.cookies.get(COOKIE_NAME))
        response.delete_cookie(COOKIE_NAME, path="/")
        return {"ok": True}

    @app.get("/account")
    @access.serialized
    def account_profile(request: Request, response: Response) -> dict[str, Any]:
        response.headers["Cache-Control"] = "no-store"
        return access.profile(access.user(request))

    @app.post("/account/profile")
    @access.serialized
    def update_profile(body: ProfileBody, request: Request) -> dict[str, Any]:
        if not body.name.strip():
            raise ValidationError("Enter your name.")
        user = access.user(request)
        updated = auth.repository.profile(
            user.id, body.name.strip(), body.phone.strip(), body.country.strip(), body.bio.strip()
        )
        return access.profile(updated)

    @app.get("/admin/accounts")
    @access.serialized
    def admin_accounts() -> list[dict[str, Any]]:
        return [access.profile(account) for account in auth.repository.list_all()]

    @app.post("/admin/accounts/{account_id}/access")
    @access.serialized
    def admin_access(account_id: int, body: AccountControl, request: Request) -> dict[str, Any]:
        auth.repository.get(account_id)
        return access.profile(
            auth.repository.set_access(account_id, enabled=body.enabled, listed=body.listed)
        )

    @app.post("/admin/accounts/{account_id}/worker")
    @access.serialized
    def admin_link(account_id: int, body: WorkerLink) -> dict[str, Any]:
        if auth.repository.conversations(account_id):
            raise ValidationError(
                "This account already has a learning journey and cannot be relinked."
            )
        access.context.repos.workers.get(body.worker_id)
        return access.profile(auth.repository.link_worker(account_id, body.worker_id))

    @app.post("/admin/accounts/{account_id}/profile")
    @access.serialized
    def admin_profile(account_id: int, body: ProfileBody) -> dict[str, Any]:
        auth.repository.get(account_id)
        if not body.name.strip():
            raise ValidationError("Enter a name.")
        return access.profile(
            auth.repository.profile(
                account_id,
                body.name.strip(),
                body.phone.strip(),
                body.country.strip(),
                body.bio.strip(),
            )
        )
