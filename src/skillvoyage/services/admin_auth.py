"""Dedicated console authentication independent of customer/worker registration."""

import hashlib
import secrets
import time
from collections.abc import Callable

from skillvoyage.config import WebSettings
from skillvoyage.domain.accounts import Administrator
from skillvoyage.errors import AuthenticationError
from skillvoyage.services.accounts import _hash_password, _matches
from skillvoyage.storage.repositories import Repositories

ADMIN_SESSION_SECONDS = 8 * 60 * 60


class AdminAuthentication:
    """Authenticate the configured console operator and issue independent admin sessions."""

    def __init__(
        self, repos: Repositories, settings: WebSettings, clock: Callable[[], float] = time.time
    ) -> None:
        self._repos, self._clock = repos, clock
        existing = repos.administrators.credentials(settings.admin_username)
        if (
            existing is None
            or not _matches(settings.admin_password, existing[1])
            or not existing[0].enabled
        ):
            repos.administrators.configure(
                settings.admin_username, _hash_password(settings.admin_password)
            )

    def login(self, username: str, password: str, client: str) -> Administrator:
        """Verify a console username; public account credentials cannot grant administration."""
        username = username.strip()
        key = hashlib.sha256(f"admin|{client}|{username}".encode()).hexdigest()
        now = self._clock()
        if self._repos.accounts.login_failures(key, now - 900) >= 10:
            raise AuthenticationError("Too many sign-in attempts. Please try again in 15 minutes.")
        credentials = self._repos.administrators.credentials(username)
        valid = _matches(password, credentials[1]) if credentials else False
        if not credentials or not valid or not credentials[0].enabled:
            self._repos.accounts.failed_login(key, now)
            raise AuthenticationError("Username or password is incorrect.")
        return credentials[0]

    def issue(self, operator: Administrator) -> str:
        """Issue an opaque, hashed server-side console session."""
        token = secrets.token_urlsafe(32)
        self._repos.administrators.issue(
            self._digest(token), operator.id, self._clock() + ADMIN_SESSION_SECONDS
        )
        return token

    @staticmethod
    def _digest(token: str) -> str:
        return hashlib.sha256(token.encode()).hexdigest()

    def current(self, token: str | None) -> Administrator | None:
        """Resolve only dedicated administrator sessions."""
        return (
            self._repos.administrators.current(self._digest(token), self._clock())
            if token
            else None
        )

    def logout(self, token: str | None) -> None:
        """Sign out of the console without altering any customer account session."""
        if token:
            self._repos.administrators.revoke(self._digest(token))

    @staticmethod
    def require(operator: Administrator | None) -> Administrator:
        """Require an active console session."""
        if operator is None or not operator.enabled:
            raise AuthenticationError("Sign in to the administrator console to continue.")
        return operator
