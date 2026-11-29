import { create } from "zustand";
import type { Patient } from "@/lib/vitals/types";

interface CaseloadState {
  patients: Patient[] | null;
  setPatients: (patients: Patient[]) => void;
  clear: () => void;
}

export const useCaseloadStore = create<CaseloadState>()((set) => ({
  patients: null,
  setPatients: (patients) => set({ patients }),
  clear: () => set({ patients: null }),
}));
