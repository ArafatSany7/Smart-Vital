import type { Thresholds } from "@/lib/vitals/rules";
import { changedVitals } from "@/lib/vitals/threshold-editor";
import type { ScoredVitalKey } from "@/lib/vitals/types";
import { useThresholdStore, type ThresholdOverride } from "@/stores/thresholds";
import { api } from "./client";
import { fromThresholds, toThresholds, toTimeOrNull } from "./convert";
import type { ApiLimits, ApiScoredVital, ApiThresholds } from "./types";

export type ActionResult = { ok: true } | { ok: false; error: string };

function failure(error: unknown): ActionResult {
  return { ok: false, error: error instanceof Error ? error.message : "Something went wrong." };
}

export function overrideFrom(saved: {
  limits: ApiLimits;
  changed: ApiScoredVital[];
  updatedBy: string | null;
  updatedAt: string | null;
}): ThresholdOverride | null {
  if (saved.changed.length === 0) return null;
  return {
    thresholds: toThresholds(saved.limits),
    updatedAt: toTimeOrNull(saved.updatedAt) ?? Date.now(),
    updatedBy: saved.updatedBy ?? "a clinician",
  };
}

export async function saveThresholds(
  patientId: string,
  thresholds: Thresholds,
  vitals: readonly ScoredVitalKey[],
): Promise<ActionResult> {
  const changed = changedVitals(thresholds).filter((vital) => vitals.includes(vital));
  const path = `patients/${patientId}/thresholds`;
  try {
    const saved =
      changed.length === 0
        ? await api<ApiThresholds>(path, { method: "DELETE" })
        : await api<ApiThresholds>(path, {
            method: "PUT",
            body: { limits: fromThresholds(thresholds, changed) },
          });
    useThresholdStore.getState().setOverride(
      patientId,
      overrideFrom({
        limits: saved.limits,
        changed: saved.changed,
        updatedBy: saved.updated_by_name,
        updatedAt: saved.updated_at,
      }),
    );
    return { ok: true };
  } catch (error) {
    return failure(error);
  }
}

export async function simulateDeterioration(patientId: string): Promise<ActionResult> {
  try {
    await api(`patients/${patientId}/deteriorate`, { method: "POST", body: { readings: 30 } });
    return { ok: true };
  } catch (error) {
    return failure(error);
  }
}
