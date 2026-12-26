"""Plain data objects, independent of the web framework and the database."""

from dataclasses import dataclass, field
from datetime import datetime
from enum import StrEnum

DEMO_USERNAME = "demo-visitor"  # the shared account of the optional public demo

ANSWERED_FOR = 8  # hours an answer covers: as long as the same patient's alarm stays quiet
DECISIONS = ("sepsis", "not_sepsis", "already", "later")
# The Surviving Sepsis Campaign hour-1 bundle (2018).
STEPS = ("lactate", "cultures", "antibiotics", "fluids", "vasopressors")


class Role(StrEnum):
    ANALYST = "analyst"
    ADMIN = "admin"


@dataclass(frozen=True)
class User:
    id: int
    username: str
    password_hash: str
    role: Role
    active: bool = True


@dataclass(frozen=True)
class SecondFactor:
    """An authenticator app on an account. In use once a first code has confirmed it."""

    sealed_secret: str
    confirmed: bool = False
    last_step: int = 0  # the 30-second step of the last accepted code, which cannot be used again


@dataclass(frozen=True)
class ApiKey:
    """A key a program uses. Only its first characters are kept in the clear, to tell keys apart."""

    id: int
    name: str
    prefix: str
    created_at: datetime
    last_used_at: datetime | None = None


@dataclass(frozen=True)
class Principal:
    """The authenticated caller, as proven by the access token."""

    id: int
    username: str
    role: Role


@dataclass(frozen=True)
class Stay:
    """One patient somebody is watching: what was observed hour by hour, and the latest estimate."""

    label: str  # a bed or a nickname, never a real name
    age: int
    male: bool
    hours: list[dict]  # {"hour": n, "values": {signal: number}}, oldest first
    created_by: str
    risk: float | None = None  # None until enough vital signs were measured
    news2: int = 0
    alarm: bool = False  # the latest hour rings
    # {"decision", "hour", "at", "by", "steps": {step: when}}, oldest first
    responses: list[dict] = field(default_factory=list)
    rang: int = 0  # how many times the alarm has rung over the stay
    id: int | None = None
    created_at: datetime | None = None
    updated_at: datetime | None = None

    @property
    def observed(self) -> int:
        """Hours the patient has been watched, gaps included."""
        return self.hours[-1]["hour"] - self.hours[0]["hour"] + 1

    @property
    def seen(self) -> bool:
        """Somebody answered recently enough to cover the latest hour."""
        return bool(self.responses) and self.hours[-1]["hour"] < self.responses[-1]["hour"] + ANSWERED_FOR


@dataclass(frozen=True)
class AuditEvent:
    actor: str
    action: str
    detail: str = ""
    ip: str = ""
    at: datetime | None = None


@dataclass(frozen=True)
class Page[T]:
    items: list[T] = field(default_factory=list)
    total: int = 0
