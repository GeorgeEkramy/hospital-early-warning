"""NEWS2, the bedside score wards use: points for each sign and the response each total asks for.

Royal College of Physicians. National Early Warning Score (NEWS) 2, 2017 (charts 1 and 4). The training data
records no consciousness, so the model was compared with the score without it.
"""

import numpy as np
import pandas as pd

# Signal -> upper edges of each band and the points of each band (Royal College of Physicians, 2017).
_BANDS = {
    "Resp": ((8, 11, 20, 24), (3, 1, 0, 2, 3)),
    "O2Sat": ((91, 93, 95), (3, 2, 1, 0)),
    "SBP": ((90, 100, 110, 219), (3, 2, 1, 0, 3)),
    "HR": ((40, 50, 90, 110, 130), (3, 1, 0, 1, 2, 3)),
    "Temp": ((35, 36, 38, 39), (3, 1, 0, 1, 2)),
}
ON_OXYGEN = 2
CONFUSED = 3  # new confusion, or anything but alert


def points(values: pd.DataFrame) -> pd.DataFrame:
    """Points of each sign from the latest values; a sign nobody recorded scores nothing.

    Columns ``Confused`` and ``Oxygen`` (1 for yes) are optional: the sheet asks them, the datasets do not.
    """
    out = {}
    for name, (edges, scores) in _BANDS.items():
        v = values[name].to_numpy(dtype=float)
        out[name] = np.where(np.isnan(v), 0, np.asarray(scores)[np.searchsorted(edges, v, side="left")])
    oxygen = values["FiO2"].to_numpy(dtype=float) > 0.21
    if "Oxygen" in values:
        oxygen |= values["Oxygen"].to_numpy() == 1
    out["Oxygen"] = np.where(oxygen, ON_OXYGEN, 0)
    out["Confused"] = np.where(values["Confused"].to_numpy() == 1, CONFUSED, 0) if "Confused" in values else 0
    return pd.DataFrame(out, index=values.index)


def news2(values: pd.DataFrame) -> pd.Series:
    return points(values).sum(axis=1)


def response(signs: pd.DataFrame) -> list[str]:
    """What each hour's score asks of the ward: routine, nurse, ward, urgent or emergency."""
    total, red = signs.sum(axis=1), signs.max(axis=1) >= 3  # red: one sign alone scores 3
    levels = [total >= 7, total >= 5, red, total >= 1]
    return np.select(levels, ["emergency", "urgent", "ward", "nurse"], "routine").tolist()
