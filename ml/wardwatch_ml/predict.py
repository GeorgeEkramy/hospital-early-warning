"""Serving both models. Inputs arrive already validated; files are checked against their seals."""

from dataclasses import dataclass
from pathlib import Path

import numpy as np
import pandas as pd

from . import files, readmit
from .catalog import SIGNALS, VITALS
from .features import features
from .rules import points, response

ENOUGH_VITALS = 3  # fewer different vital signs than this and no estimate is given
REASONS = 4


@dataclass(frozen=True)
class Hour:
    hour: int
    risk: float
    news2: int
    response: str  # what NEWS2 asks of the ward at this hour


@dataclass(frozen=True)
class Watch:
    """A stay so far. ``hours`` is empty when too little was measured to say anything."""

    hours: list[Hour]
    reasons: list[tuple[str, float]]  # input and how far it moved the latest answer (log-odds)
    vitals_seen: int
    consciousness: bool = False  # recorded at least once


@dataclass(frozen=True)
class Return:
    probability: float
    band: str  # usual, raised or high
    usual: float
    reasons: list[tuple[str, float]]


def _largest(names: list[str], moved: np.ndarray) -> list[tuple[str, float]]:
    order = np.argsort(-np.abs(moved))[:REASONS]
    return [(names[i], round(float(moved[i]), 3)) for i in order]


class Sepsis:
    def __init__(self, folder: Path):
        self.meta = files.opened(folder)
        self.booster = files.load_model(folder / "model.txt.gz")

    def watch(self, hours: list[dict], age: float, male: bool) -> Watch:
        """``hours`` holds ``{"hour": n, "values": {signal: number}}``, one per hour, oldest first.

        An hour may also say ``confused`` and ``oxygen``: they count towards NEWS2, not towards the model.
        """
        rows = pd.DataFrame(
            [{name: row["values"].get(name, np.nan) for name in SIGNALS} for row in hours],
            index=[row["hour"] for row in hours],
            dtype=float,
        )
        seen = int(rows[list(VITALS)].notna().any().sum())
        if seen < ENOUGH_VITALS:
            return Watch([], [], seen)
        # The model learnt from one row an hour: an hour nobody wrote down is an empty row, not a skip.
        grid = range(int(rows.index[0]), int(rows.index[-1]) + 1)
        rows = rows.reindex(grid).rename_axis("ICULOS").reset_index()
        asked = pd.DataFrame(
            [{"Confused": row.get("confused"), "Oxygen": row.get("oxygen")} for row in hours],
            index=[row["hour"] for row in hours],
            dtype=float,
        )
        rows = rows.assign(patient=0, Age=age, Gender=int(male))
        x = features(rows)
        columns = self.meta["columns"]
        risk = self.booster.predict(x[columns].to_numpy(), num_threads=1)
        # Like a vital sign, what was last recorded stands until it is recorded again.
        latest = asked.reindex(grid).ffill()
        signs = points(x.assign(**{name: latest[name].to_numpy() for name in latest}))
        moved = self.booster.predict(x[columns].to_numpy()[-1:], pred_contrib=True, num_threads=1)[0][:-1]
        return Watch(
            [
                Hour(int(h), float(p), int(s), level)
                for h, p, s, level in zip(rows.ICULOS, risk, signs.sum(axis=1), response(signs), strict=True)
            ],
            _largest(columns, moved),
            seen,
            bool(asked["Confused"].notna().any()),
        )


class Readmission:
    def __init__(self, folder: Path):
        self.meta = files.opened(folder)
        self.booster = files.load_model(folder / "model.txt.gz")

    def assess(self, form: dict) -> Return:
        x = readmit.table(pd.DataFrame([form]))
        probability = float(self.booster.predict(x, num_threads=1)[0])
        usual, high = self.meta["usual"], self.meta["high"]
        band = "high" if probability >= high else "raised" if probability > usual else "usual"
        moved = self.booster.predict(x, pred_contrib=True, num_threads=1)[0][:-1]
        return Return(probability, band, usual, _largest(list(readmit.COLUMNS), moved))
