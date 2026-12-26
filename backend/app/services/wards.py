"""The patients an account is watching."""

from dataclasses import replace

from ..core.errors import ConflictError, InvalidInputError, NotFoundError
from ..domain.entities import AuditEvent, Page, Stay
from ..domain.ports import AuditLog, StayRepository
from .watching import watch

GONE = "That patient could not be found. They may have been removed."
FULL = "Your list is full. Remove a patient before adding another."
OLDER = "The new hour must be later than the hours already recorded."
MOST_PATIENTS = 200
MOST_HOURS = 336  # two weeks


class WardService:
    def __init__(self, stays: StayRepository, audit: AuditLog, actor: str, model):
        self._stays, self._audit, self._actor, self._model = stays, audit, actor, model

    def _assessed(self, stay: Stay) -> tuple[Stay, dict]:
        found = watch(self._model, stay.hours, stay.age, stay.male)
        if not found["enough"]:
            return replace(stay, risk=None, news2=0, alarm=False), found
        latest = found["hours"][-1]
        return replace(
            stay, risk=latest["risk"], news2=latest["news2"], alarm=latest["risk"] >= found["threshold"]
        ), found

    def save(self, stay: Stay) -> tuple[Stay, dict]:
        if self._stays.search(0, 1).total >= MOST_PATIENTS:
            raise ConflictError(FULL)
        assessed, found = self._assessed(stay)
        saved = self._stays.add(assessed)
        self._audit.record(AuditEvent(self._actor, "patient_saved", f"#{saved.id}"))  # never the values
        return saved, found

    def add_hour(self, stay_id: int, hour: int, values: dict) -> tuple[Stay, dict]:
        stay = self._get(stay_id)
        if hour <= stay.hours[-1]["hour"]:
            raise InvalidInputError(OLDER)
        if len(stay.hours) >= MOST_HOURS:
            raise InvalidInputError("This stay has as many hours as one record can hold.")
        assessed, found = self._assessed(replace(stay, hours=[*stay.hours, {"hour": hour, "values": values}]))
        saved = self._stays.replace(assessed)
        self._audit.record(AuditEvent(self._actor, "patient_updated", f"#{stay_id}"))
        return saved, found

    def search(self, offset: int, limit: int) -> Page[Stay]:
        return self._stays.search(offset, limit)

    def _get(self, stay_id: int) -> Stay:
        if not (stay := self._stays.get(stay_id)):
            raise NotFoundError(GONE)
        return stay

    def get(self, stay_id: int) -> tuple[Stay, dict]:
        stay = self._get(stay_id)
        return stay, watch(self._model, stay.hours, stay.age, stay.male)

    def remove(self, stay_id: int) -> None:
        if not self._stays.remove(stay_id):
            raise NotFoundError(GONE)
        self._audit.record(AuditEvent(self._actor, "patient_removed", f"#{stay_id}"))
