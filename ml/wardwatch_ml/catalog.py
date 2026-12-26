"""The one list of hourly observations: names, units, what a body can plausibly show, and LOINC codes."""

from dataclasses import dataclass


@dataclass(frozen=True)
class Signal:
    key: str  # column name in the PhysioNet 2019 data
    label: str
    unit: str
    low: float  # plausible limits: outside them it is a typing or device error
    high: float
    loinc: str
    vital: bool = False


_VITALS = (
    Signal("HR", "Heart rate", "beats/min", 20, 300, "8867-4", True),
    Signal("O2Sat", "Oxygen saturation", "%", 20, 100, "59408-5", True),
    Signal("Temp", "Temperature", "°C", 25, 45, "8310-5", True),
    Signal("SBP", "Systolic blood pressure", "mmHg", 30, 300, "8480-6", True),
    Signal("MAP", "Mean arterial pressure", "mmHg", 20, 300, "8478-0", True),
    Signal("DBP", "Diastolic blood pressure", "mmHg", 15, 250, "8462-4", True),
    Signal("Resp", "Breathing rate", "breaths/min", 4, 80, "9279-1", True),
)
_LABS = (
    Signal("BaseExcess", "Base excess", "mmol/L", -35, 100, "1925-7"),
    Signal("HCO3", "Bicarbonate", "mmol/L", 0, 60, "1963-8"),
    Signal("FiO2", "Inspired oxygen", "fraction", 0.2, 1, "3150-0"),
    Signal("pH", "Blood pH", "", 6.5, 8, "2744-1"),
    Signal("PaCO2", "Carbon dioxide pressure", "mmHg", 10, 150, "2019-8"),
    Signal("SaO2", "Arterial oxygen saturation", "%", 20, 100, "2708-6"),
    Signal("AST", "AST", "IU/L", 1, 10000, "1920-8"),
    Signal("BUN", "Blood urea nitrogen", "mg/dL", 1, 300, "3094-0"),
    Signal("Alkalinephos", "Alkaline phosphatase", "IU/L", 5, 5000, "6768-6"),
    Signal("Calcium", "Calcium", "mg/dL", 1, 30, "17861-6"),
    Signal("Chloride", "Chloride", "mmol/L", 60, 160, "2075-0"),
    Signal("Creatinine", "Creatinine", "mg/dL", 0.1, 50, "2160-0"),
    Signal("Bilirubin_direct", "Direct bilirubin", "mg/dL", 0, 40, "1968-7"),
    Signal("Glucose", "Glucose", "mg/dL", 10, 1200, "2345-7"),
    Signal("Lactate", "Lactate", "mmol/L", 0.1, 35, "2524-7"),
    Signal("Magnesium", "Magnesium", "mg/dL", 0.3, 12, "19123-9"),
    Signal("Phosphate", "Phosphate", "mg/dL", 0.2, 20, "2777-1"),
    Signal("Potassium", "Potassium", "mmol/L", 1, 12, "2823-3"),
    Signal("Bilirubin_total", "Total bilirubin", "mg/dL", 0, 60, "1975-2"),
    Signal("TroponinI", "Troponin I", "ng/mL", 0, 500, "10839-9"),
    Signal("Hct", "Haematocrit", "%", 5, 75, "4544-3"),
    Signal("Hgb", "Haemoglobin", "g/dL", 1, 30, "718-7"),
    Signal("PTT", "Clotting time (PTT)", "seconds", 10, 250, "14979-9"),
    Signal("WBC", "White blood cells", "10⁹/L", 0.1, 500, "6690-2"),
    Signal("Fibrinogen", "Fibrinogen", "mg/dL", 20, 1800, "3255-7"),
    Signal("Platelets", "Platelets", "10⁹/L", 1, 2500, "777-3"),
)
SIGNALS = {s.key: s for s in _VITALS + _LABS}
VITALS = tuple(s.key for s in _VITALS)
LABS = tuple(s.key for s in _LABS)
