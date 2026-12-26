"""The patients an account is watching."""

from collections import Counter
from dataclasses import replace
from datetime import UTC, datetime

from ..core.errors import ConflictError, InvalidInputError, NotFoundError
from ..domain.entities import DECISIONS, AuditEvent, Page, Stay
from ..domain.ports import AuditLog, StayRepository
from .watching import watch

GONE = "That patient could not be found. They may have been removed."
FULL = "Your list is full. Remove a patient before adding another."
OLDER = "The new hour must be later than the hours already recorded."
MOST_PATIENTS = 200
MOST_HOURS = 336  # two weeks
MOST_ANSWERS = 100
UNDECIDED = "Record that you are treating this as sepsis before ticking a step."


class WardService:
    def __init__(self, stays: StayRepository, audit: AuditLog, actor: str, model):
        self._stays, self._audit, self._actor, self._model = stays, audit, actor, model

    def _assessed(self, stay: Stay) -> tuple[Stay, dict]:
        found = watch(self._model, stay.hours, stay.age, stay.male)
        if not found["enough"]:
            return replace(stay, risk=None, news2=0, alarm=False), found
        latest = found["hours"][-1]
        return replace(
            stay,
            risk=latest["risk"],
            news2=latest["news2"],
            alarm=latest["risk"] >= found["threshold"],
            rang=sum(h["alarm"] for h in found["hours"]),
        ), found

    def save(self, stay: Stay) -> tuple[Stay, dict]:
        if self._stays.search(0, 1).total >= MOST_PATIENTS:
            raise ConflictError(FULL)
        assessed, found = self._assessed(stay)
        saved = self._stays.add(assessed)
        self._audit.record(AuditEvent(self._actor, "patient_saved", f"#{saved.id}"))  # never the values
        return saved, found

    def add_hour(self, stay_id: int, record: dict) -> tuple[Stay, dict]:
        stay = self._get(stay_id)
        if record["hour"] <= stay.hours[-1]["hour"]:
            raise InvalidInputError(OLDER)
        if len(stay.hours) >= MOST_HOURS:
            raise InvalidInputError("This stay has as many hours as one record can hold.")
        assessed, found = self._assessed(replace(stay, hours=[*stay.hours, record]))
        saved = self._stays.replace(assessed)
        self._audit.record(AuditEvent(self._actor, "patient_updated", f"#{stay_id}"))
        return saved, found

    def search(self, offset: int, limit: int) -> Page[Stay]:
        return self._stays.search(offset, limit)

    def record(self) -> dict:
        """How often the alarm rings on this ward, beside what testing led to expect.

        A threshold does not carry over between hospitals, so a ward has to watch its own.
        """
        stays = self._stays.search(0, MOST_PATIENTS).items
        days = sum(stay.observed for stay in stays) / 24
        alarms = sum(stay.rang for stay in stays)
        tested = self._model.meta["at_threshold"]
        answers = Counter(answer["decision"] for stay in stays for answer in stay.responses)
        return {
            "patients": len(stays),
            "patient_days": days,
            "alarms": alarms,
            "alarms_per_patient_day": alarms / days if days else 0.0,
            # all alarms, right and wrong: testing reports the false ones and the share that are right
            "expected_per_patient_day": tested["false_alarms_per_patient_day"]
            / (1 - tested["alarm_precision"]),
            "unanswered": sum(stay.alarm and not stay.seen for stay in stays),
            "answers": {decision: answers[decision] for decision in DECISIONS},
        }

    def _get(self, stay_id: int) -> Stay:
        if not (stay := self._stays.get(stay_id)):
            raise NotFoundError(GONE)
        return stay

    def get(self, stay_id: int) -> tuple[Stay, dict]:
        stay = self._get(stay_id)
        return stay, watch(self._model, stay.hours, stay.age, stay.male)

    def answer(self, stay_id: int, decision: str) -> tuple[Stay, dict]:
        """What somebody decided about this patient's alarm, with who and when."""
        stay = self._get(stay_id)
        if len(stay.responses) >= MOST_ANSWERS:
            raise InvalidInputError("This patient has as many answers as one record can hold.")
        response = {
            "decision": decision,
            "hour": stay.hours[-1]["hour"],
            "at": datetime.now(UTC).isoformat(),
            "by": self._actor,
            "steps": {},
        }
        saved = self._stays.replace(replace(stay, responses=[*stay.responses, response]))
        self._audit.record(AuditEvent(self._actor, "alarm_answered", f"#{stay_id}"))
        return self.get(saved.id)

    def step(self, stay_id: int, step: str, done: bool) -> tuple[Stay, dict]:
        """Tick or untick one step of the bundle. The first tick keeps its time."""
        stay = self._get(stay_id)
        if not stay.responses or stay.responses[-1]["decision"] != "sepsis":
            raise InvalidInputError(UNDECIDED)
        steps = dict(stay.responses[-1]["steps"])
        if done:
            steps.setdefault(step, datetime.now(UTC).isoformat())
        else:
            steps.pop(step, None)
        latest = stay.responses[-1] | {"steps": steps}
        saved = self._stays.replace(replace(stay, responses=[*stay.responses[:-1], latest]))
        self._audit.record(AuditEvent(self._actor, "patient_updated", f"#{stay_id}"))
        return self.get(saved.id)

    def remove(self, stay_id: int) -> None:
        if not self._stays.remove(stay_id):
            raise NotFoundError(GONE)
        self._audit.record(AuditEvent(self._actor, "patient_removed", f"#{stay_id}"))
