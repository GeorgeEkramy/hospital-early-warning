import numpy as np
import pandas as pd
import pytest

from wardwatch_ml import alarms, readmit
from wardwatch_ml.catalog import SIGNALS
from wardwatch_ml.examples import EXAMPLES
from wardwatch_ml.features import features
from wardwatch_ml.rules import news2, points, response


def stay(patient: int, hours: int, seed: int) -> pd.DataFrame:
    """Random observations with most cells empty, as in a real record."""
    random = np.random.default_rng(seed)
    frame = pd.DataFrame(
        {
            name: np.where(random.random(hours) < 0.4, random.uniform(s.low, s.high, hours), np.nan)
            for name, s in SIGNALS.items()
        }
    )
    return frame.assign(patient=patient, ICULOS=np.arange(1, hours + 1), Age=60, Gender=1)


def test_no_hour_sees_the_hours_after_it():
    both = pd.concat([stay(1, 30, 0), stay(2, 20, 1)], ignore_index=True)
    whole = features(both)

    for patient, upto in ((1, 1), (1, 9), (2, 5)):
        early = features(both[(both.patient == patient) & (upto >= both.ICULOS)].reset_index(drop=True))
        pd.testing.assert_series_equal(
            early.iloc[-1],
            whole[(both.patient == patient) & (upto == both.ICULOS)].iloc[0],
            check_names=False,
        )


def test_a_value_no_body_can_show_is_ignored():
    frame = stay(1, 3, 0).assign(HR=[80.0, 9000.0, np.nan])

    assert features(frame).HR.tolist() == [80, 80, 80]


def test_news2_adds_the_published_points():
    calm = {"Resp": 16, "O2Sat": 98, "SBP": 120, "HR": 70, "Temp": 37.0, "FiO2": np.nan}
    ill = {"Resp": 26, "O2Sat": 90, "SBP": 88, "HR": 135, "Temp": 39.5, "FiO2": 0.4}

    assert news2(pd.DataFrame([calm, ill])).tolist() == [0, 3 + 3 + 3 + 3 + 2 + 2]


def test_news2_counts_consciousness_and_oxygen_and_names_the_response():
    calm = {"Resp": 16, "O2Sat": 98, "SBP": 120, "HR": 70, "Temp": 37, "FiO2": np.nan}
    signs = points(
        pd.DataFrame(
            [
                calm,
                calm | {"HR": 100},  # 1
                calm | {"Confused": 1},  # one sign scoring 3
                calm | {"HR": 115, "Resp": 22, "Oxygen": 1},  # 6
                calm | {"HR": 135, "Resp": 26, "Confused": 1},  # 9
            ]
        ).fillna({"Confused": 0, "Oxygen": 0})
    )

    assert signs.sum(axis=1).tolist() == [0, 1, 3, 6, 9]
    assert response(signs) == ["routine", "nurse", "ward", "urgent", "emergency"]


def test_an_alarm_is_silent_for_eight_hours_and_counted_against_onset():
    hour = np.arange(1, 31)
    patient = np.repeat(1, 30)
    label = (hour >= 14).astype(int)  # onset is hour 20
    risk = (hour >= 3).astype(float)

    assert hour[alarms.alarms(patient, hour, risk, 0.5)].tolist() == [3, 11, 19, 27]
    found = alarms.measure(patient, hour, label, risk, 0.5)
    # 11 and 19 fall within 12 hours before onset; 3 is too early and 27 too late
    assert found["sensitivity"] == 1 and found["median_hours_before_onset"] == 9
    assert found["alarm_precision"] == 0.5 and found["false_alarms_per_patient_day"] == pytest.approx(
        2 / 1.25
    )


def test_the_challenge_score_is_one_for_perfect_and_nought_for_silence():
    hour = np.tile(np.arange(1, 31), 2)
    patient = np.repeat([1, 2], 30)
    label = ((patient == 1) & (hour >= 14)).astype(int)
    perfect = (patient == 1) & (hour >= 8) & (hour <= 23)

    assert alarms.utility(patient, hour, label, perfect) == pytest.approx(1)
    assert alarms.utility(patient, hour, label, np.zeros(60, dtype=bool)) == 0
    assert alarms.utility(patient, hour, label, patient == 2) < 0


def test_the_form_and_the_file_make_the_same_numbers():
    raw = pd.DataFrame(
        [
            {
                "encounter_id": 1, "patient_nbr": 5, "race": "?", "gender": "Female", "age": "[70-80)",
                "admission_type_id": 1, "discharge_disposition_id": 22, "time_in_hospital": 4,
                "num_lab_procedures": 40, "num_procedures": 1, "num_medications": 12, "number_outpatient": 0,
                "number_emergency": 1, "number_inpatient": 2, "diag_1": "250.83", "number_diagnoses": 7,
                "A1Cresult": float("nan"), "insulin": "Up", "change": "Ch", "readmitted": "<30",
            },
            {"encounter_id": 2, "discharge_disposition_id": 11},
        ]
    )  # fmt: skip
    rows = readmit.from_dataset(raw.iloc[:1])
    form = {
        "age": 75, "male": 0, "days": 4, "diagnoses": 7, "medicines": 12, "labs": 40, "procedures": 1,
        "inpatient": 2, "emergency": 1, "outpatient": 0, "earlier_stays": 0, "admission": "emergency",
        "discharged_to": "rehabilitation", "diagnosis": "diabetes", "insulin": "raised",
        "medicine_changed": "yes", "a1c": "not_done",
    }  # fmt: skip

    np.testing.assert_array_equal(readmit.table(rows), readmit.table(pd.DataFrame([form])))
    assert rows.returned.tolist() == [1]


def test_icd_codes_fall_into_their_groups():
    groups = [readmit.chapter(c) for c in ("428", "250.01", "V57", "786", "820", float("nan"))]

    assert groups == ["circulatory", "diabetes", "other", "respiratory", "injury", "other"]


def test_the_examples_stay_within_what_a_body_can_show():
    for example in EXAMPLES:
        hours = [h["hour"] for h in example["hours"]]
        assert hours == sorted(set(hours))
        for record in example["hours"]:
            assert all(SIGNALS[k].low <= v <= SIGNALS[k].high for k, v in record["values"].items())
