"""Watched patients of the signed-in account."""

from typing import Annotated, Literal

from fastapi import APIRouter, Query, Response

from ...domain.entities import STEPS, Stay
from ..deps import OwnAccount, Wards, user_limit
from ..schemas import (
    AnswerIn,
    HourIn,
    PatientDetail,
    PatientPage,
    PatientRequest,
    PatientSummary,
    StepIn,
    WardRecord,
    WatchView,
)
from ..spreadsheet import csv_download

router = APIRouter(prefix="/patients", tags=["patients"], dependencies=[user_limit("limit_default")])


def _detail(stay: Stay, found: dict) -> PatientDetail:
    return PatientDetail(
        **PatientSummary.model_validate(stay).model_dump(),
        hours=stay.hours,
        responses=stay.responses,
        watch=WatchView.model_validate(found),
    )


@router.post("", status_code=201, dependencies=[OwnAccount, user_limit("limit_predict")])
def save(body: PatientRequest, wards: Wards) -> PatientDetail:
    stay = Stay(body.label, body.age, body.sex == "male", body.records(), created_by="")
    return _detail(*wards.save(stay))


@router.get("")
def ward(
    wards: Wards,
    offset: Annotated[int, Query(ge=0, le=100_000)] = 0,
    limit: Annotated[int, Query(ge=1, le=200)] = 50,
) -> PatientPage:
    page = wards.search(offset, limit)
    return PatientPage(items=[PatientSummary.model_validate(s) for s in page.items], total=page.total)


@router.get("/export.csv")
def export(wards: Wards) -> Response:
    columns = ("label", "age", "sex", "risk", "news2", "alarm", "answered", "updated_at")
    rows = (
        [
            s.label,
            s.age,
            "male" if s.male else "female",
            s.risk,
            s.news2,
            s.alarm,
            s.seen,
            s.updated_at.isoformat(),
        ]
        for s in wards.search(0, 200).items
    )
    return csv_download("ward.csv", columns, rows)


@router.get("/record", dependencies=[user_limit("limit_predict")])
def record(wards: Wards) -> WardRecord:
    return WardRecord.model_validate(wards.record())


@router.get("/{stay_id}")
def one(stay_id: int, wards: Wards) -> PatientDetail:
    return _detail(*wards.get(stay_id))


@router.post("/{stay_id}/hours", dependencies=[OwnAccount, user_limit("limit_predict")])
def add_hour(stay_id: int, body: HourIn, wards: Wards) -> PatientDetail:
    return _detail(*wards.add_hour(stay_id, body.record()))


@router.post("/{stay_id}/responses", status_code=201, dependencies=[OwnAccount])
def answer(stay_id: int, body: AnswerIn, wards: Wards) -> PatientDetail:
    return _detail(*wards.answer(stay_id, body.decision))


@router.patch("/{stay_id}/steps/{name}", dependencies=[OwnAccount])
def step(stay_id: int, name: Literal[STEPS], body: StepIn, wards: Wards) -> PatientDetail:
    return _detail(*wards.step(stay_id, name, body.done))


@router.delete("/{stay_id}", status_code=204, dependencies=[OwnAccount])
def remove(stay_id: int, wards: Wards) -> None:
    wards.remove(stay_id)
