"""What a warning system costs and gives on a ward: alarms, not only ranking.

``SepsisLabel`` in the data turns on six hours before sepsis is recognised, so onset = first label + 6.
"""

import numpy as np
import pandas as pd

SILENCE = 8  # hours after an alarm during which the same patient does not alarm again
EARLY, OPTIMAL, LATE = -12, -6, 3  # hours around onset, as in the PhysioNet 2019 challenge


def onsets(patient: np.ndarray, hour: np.ndarray, label: np.ndarray) -> pd.Series:
    """Hour of onset for every patient who has sepsis."""
    septic = label == 1
    return pd.Series(hour[septic]).groupby(patient[septic]).min() + 6


def alarms(patient: np.ndarray, hour: np.ndarray, risk: np.ndarray, threshold: float) -> np.ndarray:
    """Which hours ring: at or over the threshold and not within ``SILENCE`` hours of the last ring."""
    rings = np.zeros(len(risk), dtype=bool)
    who, quiet_until = None, 0.0
    for i in np.flatnonzero(risk >= threshold):
        if patient[i] != who or hour[i] >= quiet_until:
            rings[i] = True
            who, quiet_until = patient[i], hour[i] + SILENCE
    return rings


def measure(
    patient: np.ndarray, hour: np.ndarray, label: np.ndarray, risk: np.ndarray, threshold: float
) -> dict:
    onset = onsets(patient, hour, label)
    rings = alarms(patient, hour, risk, threshold)
    found = pd.DataFrame({"patient": patient[rings], "hour": hour[rings]})
    found["onset"] = found.patient.map(onset)
    in_time = found[(found.hour >= found.onset + EARLY) & (found.hour <= found.onset + LATE)]
    lead = (in_time.onset - in_time.hour).groupby(in_time.patient).max()
    false = len(found) - len(in_time)
    return {
        "threshold": float(threshold),
        "sensitivity": len(lead) / max(len(onset), 1),
        "false_alarms_per_patient_day": false / (len(risk) / 24),
        "alarm_precision": len(in_time) / max(len(found), 1),
        "median_hours_before_onset": float(lead.median()) if len(lead) else 0.0,
    }


def utility(patient: np.ndarray, hour: np.ndarray, label: np.ndarray, raised: np.ndarray) -> float:
    """The PhysioNet 2019 score: 1 is perfect, 0 is never warning, below 0 is worse than that."""
    onset = pd.Series(patient).map(onsets(patient, hour, label)).to_numpy()
    t = hour - onset  # NaN for patients without sepsis
    septic = ~np.isnan(onset)
    scored = septic & (t <= LATE)
    hit = np.select(
        [t <= OPTIMAL, t <= LATE],
        [np.maximum((t - EARLY) / (OPTIMAL - EARLY), -0.05), 1 - (t - OPTIMAL) / (LATE - OPTIMAL)],
        0.0,
    )
    miss = np.where((t > OPTIMAL) & (t <= LATE), -2 * (t - OPTIMAL) / (LATE - OPTIMAL), 0.0)
    false = np.where(~septic, -0.05, 0.0)

    def total(say: np.ndarray) -> float:
        return float(np.where(scored, np.where(say, hit, miss), np.where(say, false, 0.0)).sum())

    best = total(septic & (t >= EARLY) & (t <= LATE))
    none = total(np.zeros(len(hour), dtype=bool))
    return (total(raised) - none) / (best - none)
