import { describe, expect, it } from "vitest";
import { emptyFeed } from "@/lib/vitals/feed";
import { DEFAULT_THRESHOLDS, type Thresholds } from "@/lib/vitals/rules";
import { deliveryNote, verdictText } from "@/lib/vitals/verdict";
import {
  alertChanges,
  fromThresholds,
  toAlert,
  toClassification,
  toHistoryEntry,
  toPatient,
  toThresholds,
} from "./convert";
import { applySummary, foldFeed, foldReading } from "./live-feed";
import type { ApiAlert, ApiPatient, ApiPatientSummary, ApiReading } from "./types";

const T0 = Date.parse("2026-11-28T09:00:00.000Z");

function at(seconds: number): string {
  return new Date(T0 + seconds * 1000).toISOString();
}

function apiReading(seconds: number, overrides: Partial<ApiReading> = {}): ApiReading {
  return {
    id: seconds + 1,
    patient_id: "P001",
    reading_time: at(seconds),
    received_at: at(seconds + 0.5),
    heart_rate: 72,
    spo2: 97,
    systolic_bp: 120,
    diastolic_bp: 78,
    temperature: 36.8,
    glucose: null,
    rejected: [],
    late: false,
    status: "Normal",
    method: "model",
    probabilities: { Normal: 0.96, Warning: 0.03, Critical: 0.01 },
    points: 0,
    scores: [],
    ...overrides,
  };
}

const CRASH: Partial<ApiReading> = {
  spo2: 86,
  status: "Critical",
  method: "red_flag",
  probabilities: { Normal: 0.7, Warning: 0.25, Critical: 0.05 },
  points: 3,
  scores: [{ vital: "spo2", value: 86, points: 3, severe: true, direction: "low" }],
};

function apiAlert(overrides: Partial<ApiAlert> = {}): ApiAlert {
  return {
    id: 7,
    patient_id: "P001",
    patient_name: "Test Patient",
    opened_at: at(30),
    created_at: at(31),
    failing: [
      { vital: "temperature", value: 39.4, points: 2, severe: true, direction: "high" },
      { vital: "spo2", value: 86, points: 3, severe: true, direction: "low" },
    ],
    points: 5,
    method: "model",
    p_critical: 0.87,
    critical_readings: 4,
    last_critical_at: at(39),
    state: "open",
    acknowledged_by: null,
    acknowledged_by_name: null,
    acknowledged_at: null,
    escalated: false,
    escalated_at: null,
    resolved_at: null,
    ...overrides,
  };
}

function summary(overrides: Partial<ApiPatientSummary> = {}): ApiPatientSummary {
  return {
    id: "P001",
    feed: "live",
    status: "Normal",
    last_received_at: at(10),
    handled: { duplicates: 2, late: 1, rejected: 3 },
    ...overrides,
  };
}

describe("converting API answers for the dashboard", () => {
  it("maps a patient's risk level and fields", () => {
    const patient: ApiPatient = {
      ...summary(),
      name: "Sunita Thackeray",
      age: 81,
      risk_level: 3,
      diabetic: true,
      conditions: ["Heart failure"],
      clinician_id: "C01",
      custom_thresholds: [],
      limits: {},
      thresholds_updated_by_name: null,
      thresholds_updated_at: null,
    };
    expect(toPatient(patient)).toEqual({
      id: "P001",
      name: "Sunita Thackeray",
      age: 81,
      riskLevel: "high",
      diabetic: true,
      conditions: ["Heart failure"],
      clinicianId: "C01",
    });
  });

  it("keeps the model's verdict, its confidence and the rule's points", () => {
    const classification = toClassification(apiReading(3, CRASH));
    expect(classification.status).toBe("critical");
    expect(classification.method).toBe("red_flag");
    expect(classification.probabilities).toEqual({ normal: 0.7, warning: 0.25, critical: 0.05 });
    const spo2 = classification.vitals.find((vital) => vital.key === "spo2");
    expect(spo2).toMatchObject({ value: 86, points: 3, direction: "low", status: "critical" });
    expect(classification.vitals).toHaveLength(5);
  });

  it("files rejected vitals under the dashboard's names", () => {
    const entry = toHistoryEntry(apiReading(3, { rejected: ["heart_rate", "systolic_bp"], heart_rate: null }));
    expect(entry.rejected).toEqual(["heartRate", "systolicBp"]);
    expect(entry.scores.heartRate).toBeUndefined();
    expect(entry.scores.spo2).toBe("normal");
    expect(entry.receivedAt).toBe(T0 + 3500);
  });

  it("round-trips a patient's custom thresholds", () => {
    const copd: Thresholds = { ...DEFAULT_THRESHOLDS, spo2: { severeLow: 87, mildLow: 90 } };
    const sent = fromThresholds(copd, ["spo2"]);
    expect(sent).toEqual({ spo2: { severe_low: 87, mild_low: 90 } });
    expect(toThresholds(sent)).toEqual(copd);
    expect(toThresholds({})).toEqual(DEFAULT_THRESHOLDS);
  });

  it("turns an API alert into the dashboard's alert, worst vital first", () => {
    const alert = toAlert(apiAlert({ acknowledged_by: "C01", acknowledged_by_name: "Dr Amara Okafor", acknowledged_at: at(40) }), T0 + 60_000);
    expect(alert.id).toBe("7");
    expect(alert.trigger.map((vital) => vital.key)).toEqual(["spo2", "temperature"]);
    expect(alert.readingCount).toBe(4);
    expect(alert.acknowledgedBy).toBe("Dr Amara Okafor");
    expect(alert.carriedOver).toBe(true);
    expect(alert.pCritical).toBe(0.87);
  });
});

describe("noticing alert changes between polls", () => {
  const connectedAt = T0;

  it("raises a new open alert once", () => {
    const fresh = toAlert(apiAlert(), connectedAt);
    expect(alertChanges([], [fresh]).map((event) => event.type)).toEqual(["raised"]);
    expect(alertChanges([fresh], [fresh])).toEqual([]);
  });

  it("does not raise an alert that is already acknowledged", () => {
    const seen = toAlert(apiAlert({ acknowledged_at: at(35), acknowledged_by: "C01" }), connectedAt);
    expect(alertChanges([], [seen])).toEqual([]);
  });

  it("reports escalation and resolution", () => {
    const open = toAlert(apiAlert(), connectedAt);
    const escalated = toAlert(apiAlert({ escalated: true, escalated_at: at(80) }), connectedAt);
    const resolved = toAlert(apiAlert({ state: "resolved", resolved_at: at(120) }), connectedAt);
    expect(alertChanges([open], [escalated]).map((event) => event.type)).toEqual(["escalated"]);
    expect(alertChanges([escalated], [resolved]).map((event) => event.type)).toEqual(["resolved"]);
  });
});

describe("folding polled readings into a patient's feed", () => {
  it("makes the newest reading the latest and keeps history in time order", () => {
    const feed = foldFeed({}, [apiReading(0), apiReading(6), apiReading(3)], [], 0).P001;
    expect(feed.history.map((entry) => entry.reading.timestamp)).toEqual([T0, T0 + 3000, T0 + 6000]);
    expect(feed.latest?.timestamp).toBe(T0 + 6000);
  });

  it("files a late reading in history without replacing the latest", () => {
    let feed = foldReading(emptyFeed(), apiReading(6));
    feed = foldReading(feed, apiReading(3, { ...CRASH, late: true }));
    expect(feed.history).toHaveLength(2);
    expect(feed.latest?.timestamp).toBe(T0 + 6000);
    expect(feed.classification?.status).toBe("normal");
  });

  it("ignores a reading it already has", () => {
    const feed = foldReading(emptyFeed(), apiReading(3));
    expect(foldReading(feed, apiReading(3))).toBe(feed);
  });

  it("takes the server's counts and receipt time, shifted to this browser's clock", () => {
    const feed = applySummary(emptyFeed(), summary(), 2000);
    expect(feed.lastReceivedAt).toBe(T0 + 12_000);
    expect([feed.duplicates, feed.late, feed.rejected]).toEqual([2, 1, 3]);
    expect(applySummary(feed, summary(), 2000)).toBe(feed);
  });
});

describe("explaining a verdict", () => {
  it("says when a red flag decided, and what the model alone thought", () => {
    const text = verdictText(toClassification(apiReading(3, CRASH)), 0.2);
    expect(text).toContain("red flag");
    expect(text).toContain("5%");
  });

  it("gives the chance of Critical and the alert threshold", () => {
    const reading = apiReading(3, { status: "Critical", probabilities: { Normal: 0.1, Warning: 0.4, Critical: 0.5 } });
    expect(verdictText(toClassification(reading), 0.2)).toBe(
      "The model gives a 50% chance of Critical. It alerts from 20%.",
    );
  });

  it("stays quiet for the browser's own rule", () => {
    expect(verdictText({ status: "normal", points: 0, vitals: [], method: "rule" }, 0.2)).toBeNull();
  });

  it("notes a reading delivered long after it was taken", () => {
    expect(deliveryNote(T0, T0 + 25_000)).toBe("Delivered 25 s after it was taken");
    expect(deliveryNote(T0, T0 + 900)).toBeNull();
    expect(deliveryNote(T0, undefined)).toBeNull();
  });
});
