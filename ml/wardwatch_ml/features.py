"""Inputs for each hour of a stay, built from that hour and the hours before it only.

Training and serving call the same function, so what the model learnt is what it is given.
How long ago a value was measured is left out on purpose: it mostly records each hospital's habits of
ordering tests, and leaving it out cost nothing on a hospital the model had not seen.
``frame`` holds one row per hour, sorted by patient then hour, with NaN where nothing was measured.
"""

import numpy as np
import pandas as pd

from .catalog import LABS, SIGNALS, VITALS

WINDOW = 6  # hours
STATIC = ("Age", "Gender", "ICULOS")  # who, and how long they have been here


def features(frame: pd.DataFrame) -> pd.DataFrame:
    patient = frame["patient"]
    signals = [*VITALS, *LABS]
    low = pd.Series({name: SIGNALS[name].low for name in signals})
    high = pd.Series({name: SIGNALS[name].high for name in signals})
    frame = frame.assign(**frame[signals].where(frame[signals].ge(low) & frame[signals].le(high)))
    last = frame.groupby(patient, sort=False)[signals].ffill()
    out = {name: frame[name] for name in STATIC}
    out |= {name: last[name] for name in signals}

    window = last[list(VITALS)].groupby(patient, sort=False).rolling(WINDOW, min_periods=1)
    for stat in ("mean", "min", "max", "std"):
        values = getattr(window, stat)().reset_index(level=0, drop=True)
        out |= {f"{name}_{stat}": values[name] for name in VITALS}

    # The first value of the stay. ``last`` is empty before it was measured, so no hour sees the future.
    first = frame.groupby(patient, sort=False)[signals].transform("first")
    for name in signals:
        out[f"{name}_change"] = last[name] - first[name]

    out["shock_index"] = last["HR"] / last["SBP"]
    out["pulse_pressure"] = last["SBP"] - last["DBP"]
    out["oxygen_ratio"] = last["O2Sat"] / last["FiO2"]
    out["urea_creatinine"] = last["BUN"] / last["Creatinine"]
    return pd.DataFrame(out, index=frame.index).replace([np.inf, -np.inf], np.nan).astype("float32")
