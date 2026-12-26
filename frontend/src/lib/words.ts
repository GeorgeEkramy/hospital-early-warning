/** Everything the server names by a code, said in words. */
import { msg, t } from "../i18n";

export const SIGNALS: Record<string, string> = {
  HR: msg("Heart rate"),
  O2Sat: msg("Oxygen saturation"),
  Temp: msg("Temperature"),
  SBP: msg("Systolic blood pressure"),
  MAP: msg("Mean arterial pressure"),
  DBP: msg("Diastolic blood pressure"),
  Resp: msg("Breathing rate"),
  BaseExcess: msg("Base excess"),
  HCO3: msg("Bicarbonate"),
  FiO2: msg("Inspired oxygen"),
  pH: msg("Blood pH"),
  PaCO2: msg("Carbon dioxide pressure"),
  SaO2: msg("Arterial oxygen saturation"),
  AST: msg("AST"),
  BUN: msg("Blood urea nitrogen"),
  Alkalinephos: msg("Alkaline phosphatase"),
  Calcium: msg("Calcium"),
  Chloride: msg("Chloride"),
  Creatinine: msg("Creatinine"),
  Bilirubin_direct: msg("Direct bilirubin"),
  Glucose: msg("Glucose"),
  Lactate: msg("Lactate"),
  Magnesium: msg("Magnesium"),
  Phosphate: msg("Phosphate"),
  Potassium: msg("Potassium"),
  Bilirubin_total: msg("Total bilirubin"),
  TroponinI: msg("Troponin I"),
  Hct: msg("Haematocrit"),
  Hgb: msg("Haemoglobin"),
  PTT: msg("Clotting time (PTT)"),
  WBC: msg("White blood cells"),
  Fibrinogen: msg("Fibrinogen"),
  Platelets: msg("Platelets"),
};

const DERIVED: Record<string, string> = {
  Age: msg("Age"),
  Gender: msg("Sex"),
  ICULOS: msg("Hours since arrival"),
  shock_index: msg("Heart rate compared with blood pressure"),
  pulse_pressure: msg("Gap between upper and lower blood pressure"),
  oxygen_ratio: msg("Oxygen in the blood for the oxygen given"),
  urea_creatinine: msg("Urea compared with creatinine"),
};

const SUMMARIES: [suffix: string, sentence: string][] = [
  ["_mean", msg("{name}: average of the last 6 hours")],
  ["_min", msg("{name}: lowest of the last 6 hours")],
  ["_max", msg("{name}: highest of the last 6 hours")],
  ["_std", msg("{name}: how much it swings")],
  ["_change", msg("{name}: change since arrival")],
];

export const signalName = (key: string) => t(SIGNALS[key] ?? key);

/** One input of the sepsis model, such as "Temp_change". */
export function inputName(input: string): string {
  if (input in DERIVED) return t(DERIVED[input]!);
  const summary = SUMMARIES.find(([suffix]) => input.endsWith(suffix) && input.slice(0, -suffix.length) in SIGNALS);
  return summary ? t(summary[1], { name: signalName(input.slice(0, -summary[0].length)) }) : signalName(input);
}

/** The discharge form: the name of each field. */
export const FIELDS: Record<string, string> = {
  age: msg("Age"),
  male: msg("Sex"),
  days: msg("Days in hospital"),
  diagnoses: msg("Number of diagnoses"),
  medicines: msg("Number of medicines"),
  labs: msg("Laboratory tests done"),
  procedures: msg("Procedures"),
  inpatient: msg("Hospital stays in the last year"),
  emergency: msg("Emergency visits in the last year"),
  outpatient: msg("Outpatient visits in the last year"),
  earlier_stays: msg("Earlier stays in this hospital"),
  admission: msg("How they came in"),
  discharged_to: msg("Where they go next"),
  diagnosis: msg("Main diagnosis"),
  insulin: msg("Insulin"),
  medicine_changed: msg("Diabetes medicine changed"),
  a1c: msg("HbA1c result"),
};

/** The discharge form: the choices of each list, in the order shown. */
export const CHOICES: Record<string, Record<string, string>> = {
  admission: { emergency: msg("As an emergency"), urgent: msg("Urgently"), elective: msg("Planned"), other: msg("Other") },
  discharged_to: {
    home: msg("Home"),
    home_care: msg("Home with visiting care"),
    nursing_facility: msg("A nursing facility"),
    rehabilitation: msg("Rehabilitation"),
    another_hospital: msg("Another hospital"),
    against_advice: msg("Left against advice"),
    other: msg("Other"),
  },
  diagnosis: {
    circulatory: msg("Heart and circulation"),
    respiratory: msg("Lungs and breathing"),
    digestive: msg("Digestive system"),
    diabetes: msg("Diabetes"),
    injury: msg("Injury"),
    musculoskeletal: msg("Bones and muscles"),
    genitourinary: msg("Kidneys and urinary system"),
    neoplasm: msg("Tumour"),
    mental: msg("Mental health"),
    other: msg("Other"),
  },
  insulin: { none: msg("Not on insulin"), steady: msg("Same dose"), raised: msg("Dose raised"), lowered: msg("Dose lowered") },
  medicine_changed: { no: msg("No"), yes: msg("Yes") },
  a1c: { not_done: msg("Not measured"), normal: msg("Normal"), over_7: msg("Over 7%"), over_8: msg("Over 8%") },
};
