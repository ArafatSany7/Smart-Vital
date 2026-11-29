import type { Clinician } from "@/lib/vitals/types";

export type ApiStatus = "Normal" | "Warning" | "Critical";

export type ApiVital =
  | "heart_rate"
  | "spo2"
  | "systolic_bp"
  | "diastolic_bp"
  | "temperature"
  | "glucose";

export type ApiScoredVital = Exclude<ApiVital, "diastolic_bp">;

export type ApiMethod = "model" | "red_flag" | "rule";

export type ApiLimits = Partial<Record<ApiScoredVital, Record<string, number>>>;

export interface ApiScore {
  vital: ApiScoredVital;
  value: number;
  points: number;
  severe: boolean;
  direction: "low" | "high";
}

export interface ApiReading {
  id: number;
  patient_id: string;
  reading_time: string;
  received_at: string;
  heart_rate: number | null;
  spo2: number | null;
  systolic_bp: number | null;
  diastolic_bp: number | null;
  temperature: number | null;
  glucose: number | null;
  rejected: ApiVital[];
  late: boolean;
  status: ApiStatus;
  method: ApiMethod;
  probabilities: Record<ApiStatus, number> | null;
  points: number;
  scores: ApiScore[];
}

export interface ApiAlert {
  id: number;
  patient_id: string;
  patient_name: string | null;
  opened_at: string;
  created_at: string;
  failing: ApiScore[];
  points: number;
  method: ApiMethod;
  p_critical: number | null;
  critical_readings: number;
  last_critical_at: string | null;
  state: "open" | "resolved";
  acknowledged_by: string | null;
  acknowledged_by_name: string | null;
  acknowledged_at: string | null;
  escalated: boolean;
  escalated_at: string | null;
  resolved_at: string | null;
}

export interface ApiHandled {
  duplicates: number;
  late: number;
  rejected: number;
}

export interface ApiPatientSummary {
  id: string;
  feed: "waiting" | "live" | "delayed" | "offline";
  status: ApiStatus | null;
  last_received_at: string | null;
  handled: ApiHandled;
}

export interface ApiPatient extends ApiPatientSummary {
  name: string;
  age: number;
  risk_level: 1 | 2 | 3;
  diabetic: boolean;
  conditions: string[];
  clinician_id: string;
  custom_thresholds: ApiScoredVital[];
  limits: ApiLimits;
  thresholds_updated_by_name: string | null;
  thresholds_updated_at: string | null;
}

export interface ApiFeed {
  server_time: string;
  cursor: number;
  readings: ApiReading[];
  open_alerts: ApiAlert[];
  patients: ApiPatientSummary[];
}

export interface ApiThresholds {
  patient_id: string;
  limits: ApiLimits;
  changed: ApiScoredVital[];
  updated_by_name: string | null;
  updated_at: string | null;
}

export interface ApiHealth {
  status: string;
  model: boolean;
  critical_threshold: number;
}

export interface ApiSignIn {
  clinician: Clinician;
  expires_at: string;
}
