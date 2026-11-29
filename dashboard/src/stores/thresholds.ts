import { create } from "zustand";
import { createJSONStorage, persist } from "zustand/middleware";
import { USES_API } from "@/lib/mode";
import { DEFAULT_THRESHOLDS, type Thresholds } from "@/lib/vitals/rules";
import { isDefaultThresholds } from "@/lib/vitals/threshold-editor";

export interface ThresholdOverride {
  thresholds: Thresholds;
  updatedAt: number;
  updatedBy: string;
}

interface ThresholdState {
  overrides: Record<string, ThresholdOverride>;
  save: (patientId: string, thresholds: Thresholds, by: string, at: number) => void;
  reset: (patientId: string) => void;
  replaceAll: (overrides: Record<string, ThresholdOverride>) => void;
  setOverride: (patientId: string, override: ThresholdOverride | null) => void;
}

export const useThresholdStore = create<ThresholdState>()(
  persist(
    (set) => ({
      overrides: {},
      save: (patientId, thresholds, by, at) =>
        set((state) => {
          const overrides = { ...state.overrides };
          if (isDefaultThresholds(thresholds)) delete overrides[patientId];
          else overrides[patientId] = { thresholds, updatedAt: at, updatedBy: by };
          return { overrides };
        }),
      reset: (patientId) =>
        set((state) => {
          const overrides = { ...state.overrides };
          delete overrides[patientId];
          return { overrides };
        }),
      replaceAll: (overrides) => set({ overrides }),
      setOverride: (patientId, override) =>
        set((state) => {
          const overrides = { ...state.overrides };
          if (override) overrides[patientId] = override;
          else delete overrides[patientId];
          return { overrides };
        }),
    }),
    {
      name: "smart-vitals-thresholds",
      storage: createJSONStorage(() => localStorage),
      partialize: (state) => (USES_API ? {} : { overrides: state.overrides }),
      skipHydration: true,
    },
  ),
);

export function thresholdsFor(patientId: string): Thresholds {
  return useThresholdStore.getState().overrides[patientId]?.thresholds ?? DEFAULT_THRESHOLDS;
}

export function usePatientThresholds(patientId: string): Thresholds {
  return useThresholdStore(
    (state) => state.overrides[patientId]?.thresholds ?? DEFAULT_THRESHOLDS,
  );
}

export function useThresholdOverride(patientId: string): ThresholdOverride | null {
  return useThresholdStore((state) => state.overrides[patientId] ?? null);
}
