"""The bedside score the model has to beat: NEWS2, without consciousness, which the data does not record."""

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


def news2(values: pd.DataFrame) -> pd.Series:
    """Points per row from the latest values; a value nobody measured adds nothing."""
    total = np.zeros(len(values))
    for name, (edges, points) in _BANDS.items():
        v = values[name].to_numpy(dtype=float)
        band = np.searchsorted(edges, v, side="left")
        total += np.where(np.isnan(v), 0, np.asarray(points)[band])
    total += np.where(values["FiO2"].to_numpy(dtype=float) > 0.21, ON_OXYGEN, 0)
    return pd.Series(total, index=values.index)
