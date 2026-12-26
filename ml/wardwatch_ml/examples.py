"""Made-up stays for trying the app and for the public demo. No real patient's values."""

_FIRST = {"HR": 82, "Resp": 16, "Temp": 36.9, "SBP": 124, "DBP": 74, "MAP": 90, "O2Sat": 97}


def _stay(
    label: str, age: int, sex: str, hours: int, step: dict, labs: dict, asked: dict | None = None
) -> dict:
    """Vital signs move by ``step`` an hour, with a small fixed wobble; ``labs`` are {hour: values}.

    ``asked`` are {hour: {"confused": bool, "oxygen": bool}}, what NEWS2 also wants to know.
    """
    records = []
    for hour in range(1, hours + 1):
        wobble = (hour * 7) % 3 - 1  # -1, 0 or 1, the same every time
        values = {
            key: round(first + step.get(key, 0) * hour + (wobble if key != "Temp" else wobble / 10), 1)
            for key, first in _FIRST.items()
        }
        records.append({"hour": hour, "values": values | labs.get(hour, {})} | (asked or {}).get(hour, {}))
    return {"label": label, "age": age, "sex": sex, "hours": records}


EXAMPLES = (
    _stay(
        "Bed 4",
        68,
        "male",
        18,
        {"HR": 2.4, "Resp": 0.7, "Temp": 0.12, "SBP": -2.2, "DBP": -1.2, "MAP": -1.6, "O2Sat": -0.3},
        {
            2: {"WBC": 9.1, "Creatinine": 0.9},
            14: {"WBC": 17.8, "Lactate": 3.4, "Creatinine": 1.7, "Platelets": 130},
        },
        {1: {"confused": False, "oxygen": False}, 14: {"oxygen": True}, 17: {"confused": True}},
    ),
    _stay("Bed 7", 54, "female", 18, {}, {3: {"WBC": 7.4, "Creatinine": 0.8, "Hgb": 12.9}}),
    # The public demo shows this one already answered, with the first two steps done.
    _stay(
        "Bed 9",
        72,
        "female",
        16,
        {"HR": 2.2, "Resp": 0.6, "Temp": 0.11, "SBP": -2.0, "DBP": -1.0, "MAP": -1.4, "O2Sat": -0.2},
        {12: {"WBC": 16.2, "Lactate": 2.8, "Creatinine": 1.5}},
    ),
    _stay(
        "Bed 2",
        79,
        "female",
        12,
        {"HR": 0.9, "Resp": 0.25, "Temp": 0.05, "SBP": -0.6},
        {1: {"WBC": 12.5, "Glucose": 160, "BUN": 28}},
    ),
)
