"""Score a stay without an account. Nothing about it is stored."""

from fastapi import APIRouter

from ...services.watching import watch
from ..deps import installed, ip_limit
from ..schemas import ReadmissionRequest, ReadmissionView, WatchRequest, WatchView

router = APIRouter(tags=["assess"], dependencies=[ip_limit("limit_predict")])


@router.post("/watch")
def sepsis_watch(body: WatchRequest, model=installed("sepsis")) -> WatchView:
    return WatchView.model_validate(
        watch(model, body.records(), body.age, body.sex == "male", body.threshold)
    )


@router.post("/readmission")
def readmission(body: ReadmissionRequest, model=installed("readmission")) -> ReadmissionView:
    return ReadmissionView.model_validate(model.assess(body.form()))
