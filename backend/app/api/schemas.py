"""Request and response contracts. Unknown fields and non-finite numbers are rejected."""

from datetime import datetime
from itertools import pairwise
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, StringConstraints, field_validator, model_validator
from pydantic_core import PydanticCustomError

from wardwatch_ml.catalog import SIGNALS
from wardwatch_ml.readmit import CHOICES

from ..domain.entities import DECISIONS, Role


class Strict(BaseModel):
    model_config = ConfigDict(extra="forbid", allow_inf_nan=False)


Username = Annotated[str, StringConstraints(pattern=r"^[A-Za-z0-9_.\-]{3,32}$")]
Password = Annotated[str, StringConstraints(min_length=12, max_length=128)]
Code = Annotated[str, StringConstraints(pattern=r"^\d{6}$")]  # from an authenticator app


class LoginRequest(Strict):
    username: Username
    password: Annotated[str, StringConstraints(min_length=1, max_length=128)]
    code: Code | None = None


OldPassword = Annotated[str, StringConstraints(min_length=1, max_length=128)]


class RegisterRequest(Strict):
    username: Username
    password: Password


class ResetRequest(Strict):
    username: Username
    recovery_code: Annotated[str, StringConstraints(min_length=1, max_length=64)]
    new_password: Password


class PasswordChange(Strict):
    current_password: OldPassword
    new_password: Password


class PasswordConfirm(Strict):
    password: OldPassword


class CodeConfirm(Strict):
    code: Code


class PasswordAndCode(Strict):
    password: OldPassword
    code: Code


class NewApiKey(Strict):
    name: str = Field(min_length=1, max_length=40, pattern=r"^[^\x00-\x1f<>]+$")
    password: str = Field(min_length=1, max_length=128)


class ApiKeyView(BaseModel):
    id: int
    name: str
    prefix: str
    created_at: datetime
    last_used_at: datetime | None


class ApiKeyCreated(ApiKeyView):
    key: str


class TwoStepStatus(BaseModel):
    enabled: bool


class TwoStepSetup(BaseModel):
    secret: str  # to type into the app when its camera cannot be used
    uri: str
    qr: str  # the same address as a picture, in a data: URL


class RecoveryCodeResponse(BaseModel):
    recovery_code: str


class SessionResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"  # noqa: S105
    expires_in: int
    username: str
    role: Role
    recovery_code: str | None = None  # shown once, when an account is made or reset


class UserCreate(Strict):
    username: Username
    password: Password
    role: Role = Role.ANALYST


class UserState(Strict):
    active: bool


class UserResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    username: str
    role: Role
    active: bool


class AuditResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    at: datetime
    actor: str
    action: str
    detail: str
    ip: str


# what the account calls the patient, in any language; no control characters or markup
Label = Annotated[str, StringConstraints(strip_whitespace=True, max_length=64, pattern=r"^[^\x00-\x1f<>]*$")]
SignalKey = Literal[tuple(SIGNALS)]
Sex = Literal["male", "female"]
Age = Annotated[int, Field(ge=18, le=120)]


class HourIn(Strict):
    hour: int = Field(ge=0, le=1000)  # hours since the patient arrived
    values: dict[SignalKey, float] = Field(max_length=len(SIGNALS))
    confused: bool | None = None  # new confusion, or anything but alert (NEWS2 only)
    oxygen: bool | None = None  # breathing added oxygen (NEWS2 only)

    def record(self) -> dict:
        """As it is stored and scored: what was not recorded is left out."""
        asked = self.model_dump(include={"confused", "oxygen"}, exclude_none=True)
        return {"hour": self.hour, "values": dict(self.values)} | asked

    @field_validator("values")
    @classmethod
    def _plausible(cls, values: dict[str, float]) -> dict[str, float]:
        for key, value in values.items():
            signal = SIGNALS[key]
            if not signal.low <= value <= signal.high:
                raise PydanticCustomError(
                    "out_of_range",
                    "{name} does not look right",
                    {"name": signal.label, "low": signal.low, "high": signal.high},
                )
        return values


class WatchRequest(Strict):
    age: Age
    sex: Sex
    hours: list[HourIn] = Field(min_length=1, max_length=336)
    threshold: float | None = Field(None, gt=0, lt=1)

    @model_validator(mode="after")
    def _in_order(self):
        times = [h.hour for h in self.hours]
        if any(b <= a for a, b in pairwise(times)):
            raise PydanticCustomError("hours_order", "hours out of order")
        return self

    def records(self) -> list[dict]:
        return [h.record() for h in self.hours]


class PatientRequest(WatchRequest):
    label: Label = ""


class HourView(BaseModel):
    hour: int
    risk: float
    news2: int
    response: Literal["routine", "nurse", "ward", "urgent", "emergency"]
    alarm: bool


class WatchView(BaseModel):
    enough: bool
    vitals_seen: int
    consciousness: bool
    threshold: float
    usual: float
    reasons: list[tuple[str, float]]
    hours: list[HourView]


Decision = Literal[DECISIONS]


class AnswerIn(Strict):
    decision: Decision


class StepIn(Strict):
    done: bool


class AnswerView(BaseModel):
    decision: Decision
    hour: int
    at: datetime
    by: str
    steps: dict[str, datetime]


class WardRecord(BaseModel):
    patients: int
    patient_days: float
    alarms: int
    alarms_per_patient_day: float
    expected_per_patient_day: float
    unanswered: int
    answers: dict[Decision, int]


class PatientSummary(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    label: str
    age: int
    male: bool
    risk: float | None
    news2: int
    alarm: bool
    seen: bool  # the alarm was answered
    updated_at: datetime


class PatientPage(BaseModel):
    items: list[PatientSummary]
    total: int


class PatientDetail(PatientSummary):
    hours: list[HourIn]
    responses: list[AnswerView]
    watch: WatchView


class ReadmissionRequest(Strict):
    age: Age
    sex: Sex
    days: int = Field(ge=1, le=60)
    diagnoses: int = Field(ge=1, le=20)
    medicines: int = Field(ge=0, le=100)
    labs: int = Field(ge=0, le=150)
    procedures: int = Field(ge=0, le=10)
    inpatient: int = Field(0, ge=0, le=30)
    emergency: int = Field(0, ge=0, le=60)
    outpatient: int = Field(0, ge=0, le=60)
    earlier_stays: int = Field(0, ge=0, le=60)
    admission: Literal[CHOICES["admission"]]
    discharged_to: Literal[CHOICES["discharged_to"]]
    diagnosis: Literal[CHOICES["diagnosis"]]
    insulin: Literal[CHOICES["insulin"]]
    medicine_changed: Literal[CHOICES["medicine_changed"]]
    a1c: Literal[CHOICES["a1c"]]

    def form(self) -> dict:
        return self.model_dump(exclude={"sex"}) | {"male": int(self.sex == "male")}


class ReadmissionView(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    probability: float
    band: Literal["usual", "raised", "high"]
    usual: float
    reasons: list[tuple[str, float]]
