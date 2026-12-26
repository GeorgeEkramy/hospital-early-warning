"""A mock of how a hospital system would call this: FHIR R4 Observations in, FHIR resources back.

It shows the shape of an integration. It is not certified, and it stores nothing.
"""

from datetime import date, datetime
from typing import Any, Literal

from fastapi import APIRouter
from pydantic import BaseModel, ConfigDict, Field, ValidationError

from wardwatch_ml.catalog import SIGNALS

from ...core.errors import InvalidInputError
from ...services.watching import watch
from ..deps import MACHINE, installed, user_limit
from ..schemas import WatchRequest

router = APIRouter(prefix="/fhir", tags=["fhir"], dependencies=[user_limit("limit_predict")])

LOINC = "http://loinc.org"
BY_LOINC = {s.loinc: s.key for s in SIGNALS.values()}
UNREADABLE = "An Observation could not be read. It needs a LOINC code, a time and a number."
NOTHING = "The bundle holds no observation with a LOINC code this app reads."
NOTE = "Screening estimate, not a diagnosis. NEWS2 without consciousness: {news2}."
PATIENT = "The bundle needs one Patient with a gender of male or female and a birth date."


class Bundle(BaseModel):
    """Only what is read is declared; the many other FHIR fields pass through unread."""

    model_config = ConfigDict(extra="ignore", allow_inf_nan=False)
    resourceType: Literal["Bundle"]
    entry: list[dict[str, Any]] = Field(min_length=1, max_length=2000)


def _patient(resources: list[dict]) -> tuple[int, str]:
    patient = next((r for r in resources if r.get("resourceType") == "Patient"), None)
    if not patient or patient.get("gender") not in ("male", "female"):
        raise InvalidInputError(PATIENT)
    try:
        born = date.fromisoformat(str(patient.get("birthDate"))[:10])
    except ValueError:
        raise InvalidInputError(PATIENT) from None
    today = date.today()
    return today.year - born.year - ((today.month, today.day) < (born.month, born.day)), patient["gender"]


def _hours(resources: list[dict]) -> list[dict]:
    """Observations grouped by the hour after the first one. A later value in an hour replaces an earlier."""
    seen = []
    for resource in resources:
        if resource.get("resourceType") != "Observation":
            continue
        try:
            codes = [c["code"] for c in resource["code"]["coding"] if c.get("system") == LOINC]
            key = next((BY_LOINC[code] for code in codes if code in BY_LOINC), None)
            if key is None:
                continue  # an observation this app does not read
            moment = datetime.fromisoformat(str(resource["effectiveDateTime"]).replace("Z", "+00:00"))
            seen.append((moment.timestamp(), key, float(resource["valueQuantity"]["value"])))
        except (KeyError, TypeError, ValueError, AttributeError):
            raise InvalidInputError(UNREADABLE) from None
    if not seen:
        raise InvalidInputError(NOTHING)
    seen.sort()
    start, hours = seen[0][0], {}
    for moment, key, value in seen:
        hours.setdefault(int((moment - start) // 3600) + 1, {})[key] = value
    return [{"hour": hour, "values": values} for hour, values in sorted(hours.items())]


@router.post("/assess", openapi_extra=MACHINE)
def assess_bundle(body: Bundle, model=installed("sepsis")) -> dict:
    resources = [e["resource"] for e in body.entry if isinstance(e.get("resource"), dict)]
    age, sex = _patient(resources)
    try:  # the same limits as the app's own form
        request = WatchRequest(age=age, sex=sex, hours=_hours(resources))
    except ValidationError:
        raise InvalidInputError(
            "The bundle holds an age, a time span or a value outside what this app reads."
        ) from None
    found = watch(model, request.records(), request.age, sex == "male")
    if not found["enough"]:
        raise InvalidInputError("Too few vital signs to say anything: send at least three kinds.")
    latest = found["hours"][-1]
    entries = [
        {
            "resourceType": "RiskAssessment",
            "status": "preliminary",
            "code": {"text": "Sepsis within six hours"},
            "prediction": [
                {
                    "outcome": {"text": "sepsis"},
                    "probabilityDecimal": round(latest["risk"], 4),
                    "qualitativeRisk": {
                        "text": "alarm" if latest["risk"] >= found["threshold"] else "no alarm"
                    },
                }
            ],
            "note": [{"text": NOTE.format(news2=latest["news2"])}],
        }
    ]
    if latest["risk"] >= found["threshold"]:
        entries.append(
            {
                "resourceType": "Flag",
                "status": "active",
                "code": {"text": "Review for possible sepsis"},
            }
        )
    return {"resourceType": "Bundle", "type": "collection", "entry": [{"resource": r} for r in entries]}
