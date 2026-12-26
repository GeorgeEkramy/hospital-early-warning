"""From observations to what a ward sees: risk hour by hour, the alarms and the bedside score."""

import numpy as np

from wardwatch_ml.alarms import alarms
from wardwatch_ml.predict import Sepsis


def watch(model: Sepsis, hours: list[dict], age: int, male: bool, threshold: float | None = None) -> dict:
    found = model.watch(hours, age, male)
    threshold = threshold or model.meta["threshold"]
    when = np.array([h.hour for h in found.hours])
    risk = np.array([h.risk for h in found.hours])
    rings = alarms(np.zeros(len(when)), when, risk, threshold)
    return {
        "enough": bool(found.hours),
        "vitals_seen": found.vitals_seen,
        "consciousness": found.consciousness,
        "threshold": threshold,
        "usual": model.meta["rate"],  # share of all hours that were labelled septic
        "reasons": found.reasons,
        "hours": [
            {
                "hour": h.hour,
                "risk": h.risk,
                "news2": h.news2,
                "response": h.response,
                "alarm": bool(ring),
            }
            for h, ring in zip(found.hours, rings, strict=True)
        ],
    }
