"""Shared identities for the tourist site and worker learning platform."""

from dataclasses import dataclass
from typing import Literal

AccountRole = Literal["tourist", "guide"]


@dataclass(frozen=True, slots=True)
class Account:
    """An identity; credentials and session tokens never leave storage."""

    id: int
    email: str
    name: str
    role: AccountRole
    worker_id: int | None
    enabled: bool
    listed: bool
    phone: str
    country: str
    bio: str
    created_on: str


@dataclass(frozen=True, slots=True)
class Administrator:
    """A console operator kept outside tourist and guide accounts."""

    id: int
    username: str
    enabled: bool
