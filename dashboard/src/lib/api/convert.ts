import { alertState, type Alert, type AlertEvent, type AlertVital } from "@/lib/vitals/alerts";
import type { HistoryEntry } from "@/lib/vitals/feed";
import {
  DEFAULT_THRESHOLDS,
  SCORED_VITALS,
  statusFromPoints,
  type Classification,
  type Probabilities,
  type Thresholds,
  type VitalLimits,
} from "@/lib/vitals/rules";
import type { Patient, Reading, RiskLevel, ScoredVitalKey, Status, VitalKey } from "@/lib/vitals/types";
import type {
  ApiAlert,
  ApiLimits,
  ApiPatient,
  ApiReading,
  ApiScore,
  ApiScoredVital,
  ApiStatus,
  ApiVital,
} from "./types";

export const VITAL_FROM_API: Record<ApiVital, VitalKey> = {
  heart_rate: "heartRate",
  spo2: "spo2",
  systolic_bp: "systolicBp",
  diastolic_bp: "diastolicBp",
  temperature: "temperature",
  glucose: "glucose",
};

export const VITAL_TO_API: Record<ScoredVitalKey, ApiScoredVital> = {
  heartRate: "heart_rate",
  spo2: "spo2",
  systolicBp: "systolic_bp",
  temperature: "temperature",
  glucose: "glucose",
};

const STATUS_FROM_API: Record<ApiStatus, Status> = {
  Normal: "normal",
  Warning: "warning",
  Critical: "critical",
};

const RISK_FROM_API: Record<1 | 2 | 3, RiskLevel> = { 1: "low", 2: "medium", 3: "high" };

const LIMIT_FROM_API = {
  severe_low: "severeLow",
  mild_low: "mildLow",
  mild_high: "mildHigh",
  severe_high: "severeHigh",
} as const;

type ApiLimitKey = keyof typeof LIMIT_FROM_API;

export function toTime(value: string): number {
  return Date.parse(value);
}

export function toTimeOrNull(value: string | null): number | null {
  return value === null ? null : Date.parse(value);
}

export function toPatient(patient: ApiPatient): Patient {
  return {
    id: patient.id,
    name: patient.name,
    age: patient.age,
    riskLevel: RISK_FROM_API[patient.risk_level],
    diabetic: patient.diabetic,
    conditions: patient.conditions,
    clinicianId: patient.clinician_id,
  };
}

export function toReading(reading: ApiReading): Reading {
  return {
    patientId: reading.patient_id,
    timestamp: toTime(reading.reading_time),
    heartRate: reading.heart_rate,
    spo2: reading.spo2,
    systolicBp: reading.systolic_bp,
    diastolicBp: reading.diastolic_bp,
    temperature: reading.temperature,
    glucose: reading.glucose,
  };
}

export function toProbabilities(values: Record<ApiStatus, number> | null): Probabilities | null {
  if (!values) return null;
  return { normal: values.Normal ?? 0, warning: values.Warning ?? 0, critical: values.Critical ?? 0 };
}

export function toClassification(reading: ApiReading): Classification {
  const values = toReading(reading);
  const found = new Map<VitalKey, ApiScore>(
    reading.scores.map((score) => [VITAL_FROM_API[score.vital], score]),
  );
  const vitals = SCORED_VITALS.map((key) => {
    const score = found.get(key);
    const points = score?.points ?? 0;
    return {
      key,
      value: values[key],
      points,
      direction: score?.direction ?? null,
      status: statusFromPoints(points),
    };
  });
  return {
    status: STATUS_FROM_API[reading.status],
    points: reading.points,
    vitals,
    method: reading.method,
    probabilities: toProbabilities(reading.probabilities),
  };
}

export function toHistoryEntry(
  reading: ApiReading,
  classification: Classification = toClassification(reading),
): HistoryEntry {
  const scores: Partial<Record<ScoredVitalKey, Status>> = {};
  for (const vital of classification.vitals) {
    if (vital.value !== null) scores[vital.key] = vital.status;
  }
  return {
    reading: toReading(reading),
    status: classification.status,
    points: reading.points,
    rejected: reading.rejected.map((key) => VITAL_FROM_API[key]),
    late: reading.late,
    scores,
    method: reading.method,
    probabilities: classification.probabilities,
    receivedAt: toTime(reading.received_at),
  };
}

export function toLimits(limits: Record<string, number>): VitalLimits {
  const result: VitalLimits = {};
  for (const [key, value] of Object.entries(limits)) {
    if (key in LIMIT_FROM_API) result[LIMIT_FROM_API[key as ApiLimitKey]] = value;
  }
  return result;
}

export function toThresholds(limits: ApiLimits): Thresholds {
  const thresholds: Thresholds = { ...DEFAULT_THRESHOLDS };
  for (const key of SCORED_VITALS) {
    const own = limits[VITAL_TO_API[key]];
    if (own) thresholds[key] = toLimits(own);
  }
  return thresholds;
}

export function fromThresholds(thresholds: Thresholds, vitals: readonly ScoredVitalKey[]): ApiLimits {
  const result: ApiLimits = {};
  for (const key of vitals) {
    const limits: Record<string, number> = {};
    for (const [apiKey, ownKey] of Object.entries(LIMIT_FROM_API)) {
      const value = thresholds[key][ownKey];
      if (value !== undefined) limits[apiKey] = value;
    }
    result[VITAL_TO_API[key]] = limits;
  }
  return result;
}

function toAlertVital(score: ApiScore): AlertVital {
  return {
    key: VITAL_FROM_API[score.vital] as ScoredVitalKey,
    value: score.value,
    points: score.points,
    direction: score.direction,
  };
}

export function toAlert(alert: ApiAlert, connectedAt: number): Alert {
  const trigger = alert.failing.map(toAlertVital).sort((a, b) => b.points - a.points);
  const startedAt = toTime(alert.opened_at);
  const raisedAt = toTime(alert.created_at);
  return {
    id: String(alert.id),
    patientId: alert.patient_id,
    startedAt,
    raisedAt,
    lastCriticalAt: toTimeOrNull(alert.last_critical_at) ?? startedAt,
    readingCount: alert.critical_readings,
    points: alert.points,
    trigger,
    latest: trigger,
    acknowledgedAt: toTimeOrNull(alert.acknowledged_at),
    acknowledgedBy: alert.acknowledged_by_name ?? alert.acknowledged_by,
    escalatedAt: toTimeOrNull(alert.escalated_at),
    resolvedAt: toTimeOrNull(alert.resolved_at),
    historical: false,
    carriedOver: raisedAt < connectedAt,
    method: alert.method,
    pCritical: alert.p_critical,
  };
}

export function alertChanges(before: readonly Alert[], after: readonly Alert[]): AlertEvent[] {
  const previous = new Map(before.map((alert) => [alert.id, alert]));
  const events: AlertEvent[] = [];
  for (const alert of after) {
    const old = previous.get(alert.id);
    const state = alertState(alert);
    if (state === "resolved") {
      if (old && old.resolvedAt === null) events.push({ type: "resolved", alert });
    } else if (!old) {
      if (state === "open") events.push({ type: "raised", alert });
    } else if (state === "open" && old.escalatedAt === null && alert.escalatedAt !== null) {
      events.push({ type: "escalated", alert });
    }
  }
  return events;
}
