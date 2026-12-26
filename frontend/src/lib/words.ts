/** Everything the server names by a code, said in words. */
import { msg, t } from "../i18n";
import type { Decision, Escalation, Step } from "./types";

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

/** What NEWS2 asks besides numbers, answered yes or no for an hour. */
export const ASKED = [
  ["confused", msg("New confusion or not fully alert")],
  ["oxygen", msg("Breathing extra oxygen")],
] as const;

/** Royal College of Physicians, NEWS2 (2017), chart 4: how often to look, and who. */
export const RESPONSES: Record<Escalation, string> = {
  routine: msg("Routine: repeat the observations at least every 12 hours."),
  nurse: msg("Low: a registered nurse assesses. Repeat at least every 4 to 6 hours."),
  ward: msg("One sign is very abnormal: the ward doctor reviews. Repeat at least every hour."),
  urgent: msg("Urgent: a clinician skilled in acute care assesses. Repeat at least every hour."),
  emergency: msg("Emergency: a critical care team assesses. Monitor continuously."),
};

export const DECISIONS: Record<Decision, string> = {
  sepsis: msg("Treating as sepsis"),
  not_sepsis: msg("Assessed: not sepsis"),
  already: msg("Already being treated"),
  later: msg("Will check again"),
};

/** The Surviving Sepsis Campaign hour-1 bundle (2018), in its order. */
export const STEPS: Record<Step, string> = {
  lactate: msg("Measure lactate; repeat it if above 2 mmol/L"),
  cultures: msg("Take blood cultures before antibiotics"),
  antibiotics: msg("Give broad-spectrum antibiotics"),
  fluids: msg("If pressure is low or lactate is 4 or more: 30 mL/kg of crystalloid fluid"),
  vasopressors: msg("If pressure stays low: vasopressors to keep mean pressure at 65 or more"),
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
