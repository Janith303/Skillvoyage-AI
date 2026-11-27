"""Password authentication, session lifecycle and role-based authorization."""

import hashlib
import hmac
import re
import secrets
import time
from collections.abc import Callable

from skillvoyage.domain.accounts import Account, AccountRole
from skillvoyage.errors import AuthenticationError, AuthorizationError, ValidationError
from skillvoyage.storage.accounts import AccountRepository

SESSION_SECONDS = 7 * 24 * 60 * 60
_PASSWORD_ITERATIONS = 600_000


def _hash_password(password: str, salt: str | None = None) -> str:
    salt = salt or secrets.token_hex(16)
    value = hashlib.pbkdf2_hmac(
        "sha256", password.encode(), bytes.fromhex(salt), _PASSWORD_ITERATIONS
    )
    return f"pbkdf2_sha256${_PASSWORD_ITERATIONS}${salt}${value.hex()}"


def _matches(password: str, encoded: str) -> bool:
    _, iterations, salt, expected = encoded.split("$")
    value = hashlib.pbkdf2_hmac("sha256", password.encode(), bytes.fromhex(salt), int(iterations))
    return hmac.compare_digest(value.hex(), expected)


class AccountService:
    """Authenticate the same identity on both sites without exposing password hashes."""

    def __init__(
        self, repository: AccountRepository, clock: Callable[[], float] = time.time
    ) -> None:
        self.repository, self._clock = repository, clock
        self._dummy_hash = _hash_password(secrets.token_hex(16))

    def register(self, email: str, name: str, password: str, role: AccountRole) -> Account:
        """Create a traveller or guide account; console administrators are separate identities."""
        if role not in ("tourist", "guide"):
            raise ValidationError("Only traveller and guide accounts can be registered here.")
        email, name = email.strip().casefold(), name.strip()
        if not re.fullmatch(r"[^\s@]+@[^\s@]+\.[^\s@]+", email) or len(email) > 254:
            raise ValidationError("Enter a valid email address.")
        if not name or len(name) > 60:
            raise ValidationError("Enter your name (up to 60 characters).")
        if not 10 <= len(password) <= 128:
            raise ValidationError("Use a password between 10 and 128 characters.")
        return self.repository.create(email, name, role, _hash_password(password))

    def login(
        self, email: str, password: str, client: str, role: AccountRole | None = None
    ) -> Account:
        """Check credentials with a generic error and a persistent attempt limit."""
        email = email.strip().casefold()
        key = hashlib.sha256(f"{client}|{email}".encode()).hexdigest()
        now = self._clock()
        if self.repository.login_failures(key, now - 900) >= 10:
            raise AuthenticationError("Too many sign-in attempts. Please try again in 15 minutes.")
        found = self.repository.credentials(email)
        valid = _matches(password, found[1] if found else self._dummy_hash)
        if not found or not valid or not found[0].enabled or (role and found[0].role != role):
            self.repository.failed_login(key, now)
            raise AuthenticationError(
                "Email or password is incorrect for this sign-in, or the account is unavailable."
            )
        return found[0]

    def issue(self, account: Account) -> str:
        """Create an opaque session cookie; storage keeps only its SHA-256 hash."""
        token = secrets.token_urlsafe(32)
        self.repository.new_session(
            self._digest(token), account.id, self._clock() + SESSION_SECONDS
        )
        return token

    @staticmethod
    def _digest(token: str) -> str:
        return hashlib.sha256(token.encode()).hexdigest()

    def current(self, token: str | None) -> Account | None:
        """Resolve the current signed-in identity."""
        return (
            self.repository.session_account(self._digest(token), self._clock()) if token else None
        )

    def logout(self, token: str | None) -> None:
        """Invalidate the current session on the server."""
        if token:
            self.repository.revoke(self._digest(token))

    @staticmethod
    def require(account: Account | None, role: AccountRole | None = None) -> Account:
        """Require sign-in and, when supplied, the expected customer/worker role."""
        if account is None:
            raise AuthenticationError("Please sign in to continue.")
        if role and account.role != role:
            raise AuthorizationError("This action is not available for your account.")
        return account

    def require_worker(self, account: Account | None, worker_id: int) -> Account:
        """Authorize a guide's own learning and booking data."""
        user = self.require(account, "guide")
        if user.worker_id != worker_id:
            raise AuthorizationError("This profile belongs to another guide.")
        return user

    def require_intake(self, account: Account | None, conversation_id: str) -> Account:
        """Authorize a saved learning interview."""
        user = self.require(account, "guide")
        if self.repository.intake_owner(conversation_id) != user.id:
            raise AuthorizationError("This learning journey belongs to another account.")
        return user
