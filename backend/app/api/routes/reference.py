"""What the app reads and how good each model measured. Public: nothing personal."""

from fastapi import APIRouter, Request

from wardwatch_ml.catalog import SIGNALS
from wardwatch_ml.examples import EXAMPLES

from ..deps import ip_limit

router = APIRouter(tags=["reference"], dependencies=[ip_limit("limit_default")])


@router.get("/reference")
def reference() -> list[dict]:
    return [
        {"key": s.key, "label": s.label, "unit": s.unit, "low": s.low, "high": s.high, "vital": s.vital}
        for s in SIGNALS.values()
    ]


@router.get("/examples")
def examples() -> list[dict]:
    """Made-up stays to try the app with."""
    return list(EXAMPLES)


@router.get("/model")
def model(request: Request) -> dict:
    """The measured results of every installed model, without the file checksums."""
    return {
        name: {key: value for key, value in found.meta.items() if key not in ("sha256", "columns")}
        for name, found in request.app.state.models.items()
    }
