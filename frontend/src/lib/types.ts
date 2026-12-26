/** The shapes the server answers with. */
export type Role = "admin" | "analyst";

export interface Session {
  access_token: string;
  username: string;
  role: Role;
  /** Sent once, when an account is made or its password reset. */
  recovery_code?: string | null;
}

export interface UserAccount {
  id: number;
  username: string;
  role: Role;
  active: boolean;
}

export interface AuditEvent {
  at: string;
  actor: string;
  action: string;
  detail: string;
  ip: string;
}

export type Sex = "male" | "female";

export interface Signal {
  key: string;
  label: string;
  unit: string;
  low: number;
  high: number;
  vital: boolean;
}

export interface HourIn {
  hour: number;
  values: Record<string, number>;
  /** New confusion or not fully alert, and breathing added oxygen: NEWS2 asks, the model does not. */
  confused?: boolean | null;
  oxygen?: boolean | null;
}

export type Escalation = "routine" | "nurse" | "ward" | "urgent" | "emergency";

export interface HourOut {
  hour: number;
  risk: number;
  news2: number;
  response: Escalation;
  alarm: boolean;
}

export interface Watch {
  /** False when too few vital signs were measured to say anything. */
  enough: boolean;
  vitals_seen: number;
  /** Consciousness was recorded at least once, so NEWS2 counts it. */
  consciousness: boolean;
  threshold: number;
  /** The share of all hours that were labelled septic: what an estimate is compared with. */
  usual: number;
  /** Input and how far it moved the latest estimate, in log-odds. */
  reasons: [string, number][];
  hours: HourOut[];
}

export interface Stay {
  age: number;
  sex: Sex;
  hours: HourIn[];
}

export interface Example extends Stay {
  label: string;
}

export interface Patient {
  id: number;
  label: string;
  age: number;
  male: boolean;
  risk: number | null;
  news2: number;
  alarm: boolean;
  /** Somebody answered the alarm recently enough to cover the latest hour. */
  seen: boolean;
  updated_at: string;
}

export type Decision = "sepsis" | "not_sepsis" | "already" | "later";
export type Step = "lactate" | "cultures" | "antibiotics" | "fluids" | "vasopressors";

/** What somebody decided about an alarm, and the bundle steps ticked since. */
export interface Answer {
  decision: Decision;
  hour: number;
  at: string;
  by: string;
  steps: Partial<Record<Step, string>>;
}

export interface WardRecord {
  patients: number;
  patient_days: number;
  alarms: number;
  alarms_per_patient_day: number;
  expected_per_patient_day: number;
  unanswered: number;
  answers: Record<Decision, number>;
}

export type PatientDetail = Patient & { hours: HourIn[]; responses: Answer[]; watch: Watch };

export interface Readmission {
  probability: number;
  band: "usual" | "raised" | "high";
  usual: number;
  reasons: [string, number][];
}

export interface Ranking {
  auc: number;
  average_precision: number;
  rate: number;
}

export interface Alarms {
  threshold: number;
  sensitivity: number;
  false_alarms_per_patient_day: number;
  alarm_precision: number;
  median_hours_before_onset: number;
  utility: number;
}

export interface Group {
  group: string;
  rows: number;
  rate: number;
  auc: number;
  said: number;
}

export interface SepsisModel extends Ranking {
  patients: number;
  hours: number;
  septic_patients: number;
  threshold: number;
  auc_interval: [number, number];
  at_threshold: Alarms;
  news2: Ranking & Alarms;
  /** From rare alarms to frequent ones. */
  curve: Alarms[];
  news2_curve: (Alarms & { score: number })[];
  external: { trained_on: string; tested_on: string; at_home: Ranking & Alarms; elsewhere: Ranking & Alarms; news2_elsewhere: Ranking & Alarms }[];
  ablation: { all_inputs: Ranking; without_hours_in_unit: Ranking };
  calibration: { said: number; happened: number }[];
  groups: Group[];
}

export interface ReadmissionModel extends Ranking {
  stays: number;
  patients: number;
  auc_interval: [number, number];
  simple_score: Ranking;
  top_tenth: { returned: number; share_of_all: number };
  calibration: { said: number; happened: number }[];
  groups: Group[];
}

export interface Models {
  sepsis?: SepsisModel;
  readmission?: ReadmissionModel;
}
