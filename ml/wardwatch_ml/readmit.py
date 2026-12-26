"""Readmission within 30 days: the facts somebody has at discharge, one row per stay.

The data (130 US hospitals, 1999-2008) holds adults with diabetes only, so the model speaks of them only.
``from_dataset`` and serving both end in ``table``: the same columns in the same order with the same codes.
"""

import numpy as np
import pandas as pd

NUMBERS = (
    "age",
    "male",
    "days",
    "diagnoses",
    "medicines",
    "labs",
    "procedures",
    "inpatient",
    "emergency",
    "outpatient",
    "earlier_stays",
)
CHOICES = {
    "admission": ("emergency", "urgent", "elective", "other"),
    "discharged_to": (
        "home",
        "home_care",
        "nursing_facility",
        "rehabilitation",
        "another_hospital",
        "against_advice",
        "other",
    ),
    "diagnosis": (
        "circulatory",
        "respiratory",
        "digestive",
        "diabetes",
        "injury",
        "musculoskeletal",
        "genitourinary",
        "neoplasm",
        "mental",
        "other",
    ),
    "insulin": ("none", "steady", "raised", "lowered"),
    "medicine_changed": ("no", "yes"),
    "a1c": ("not_done", "normal", "over_7", "over_8"),
}
COLUMNS = (*NUMBERS, *CHOICES)

_CHAPTERS = (
    ("circulatory", 390, 460),
    ("respiratory", 460, 520),
    ("digestive", 520, 580),
    ("injury", 800, 1000),
    ("musculoskeletal", 710, 740),
    ("genitourinary", 580, 630),
    ("neoplasm", 140, 240),
    ("mental", 290, 320),
)
_SYMPTOMS = {785: "circulatory", 786: "respiratory", 787: "digestive", 788: "genitourinary"}
_DESTINATIONS = {
    "home": (1,),
    "home_care": (6, 8),
    "nursing_facility": (3, 4, 23, 24),
    "rehabilitation": (22,),
    "another_hospital": (2, 5, 9, 10, 15, 27, 28, 29, 30),
    "against_advice": (7,),
}
DIED_OR_HOSPICE = (11, 13, 14, 19, 20, 21)  # cannot come back


def chapter(code: object) -> str:
    """The group of an ICD-9 diagnosis code."""
    text = str(code)
    if not text[:1].isdigit():
        return "other"
    number = float(text)
    if 250 <= number < 251:
        return "diabetes"
    for name, low, high in _CHAPTERS:
        if low <= number < high:
            return name
    return _SYMPTOMS.get(int(number), "other")


def table(rows: pd.DataFrame) -> np.ndarray:
    """Numbers as they are, choices as their position in ``CHOICES``."""
    out = [rows[name].to_numpy(dtype=float) for name in NUMBERS]
    for name, options in CHOICES.items():
        out.append(pd.Categorical(rows[name], categories=options).codes.astype(float))
    return np.column_stack(out)


def from_dataset(raw: pd.DataFrame) -> pd.DataFrame:
    """The UCI file as the form's fields, plus ``returned``, ``patient`` and ``race`` for measuring."""
    raw = raw[~raw.discharge_disposition_id.isin(DIED_OR_HOSPICE)].sort_values("encounter_id")
    return pd.DataFrame(
        {
            "age": raw.age.str.extract(r"\[(\d+)")[0].astype(int) + 5,
            "male": (raw.gender == "Male").astype(int),
            "days": raw.time_in_hospital,
            "diagnoses": raw.number_diagnoses,
            "medicines": raw.num_medications,
            "labs": raw.num_lab_procedures,
            "procedures": raw.num_procedures,
            "inpatient": raw.number_inpatient,
            "emergency": raw.number_emergency,
            "outpatient": raw.number_outpatient,
            "earlier_stays": raw.groupby("patient_nbr").cumcount(),  # sorted by time above
            "admission": raw.admission_type_id.map({1: "emergency", 2: "urgent", 3: "elective"}).fillna(
                "other"
            ),
            "discharged_to": raw.discharge_disposition_id.map(
                {code: place for place, codes in _DESTINATIONS.items() for code in codes}
            ).fillna("other"),
            "diagnosis": raw.diag_1.map(chapter),
            "insulin": raw.insulin.map({"No": "none", "Steady": "steady", "Up": "raised", "Down": "lowered"}),
            "medicine_changed": raw.change.map({"Ch": "yes", "No": "no"}),
            "a1c": raw.A1Cresult.map({"Norm": "normal", ">7": "over_7", ">8": "over_8"}).fillna("not_done"),
            "returned": (raw.readmitted == "<30").astype(int),
            "patient": raw.patient_nbr,
            "race": raw.race.replace("?", "not recorded"),
        }
    ).reset_index(drop=True)
