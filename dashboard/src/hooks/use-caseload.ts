"use client";

import { useMemo } from "react";
import { findPatientFor, groupByRisk, listPatientsFor } from "@/lib/data/patients";
import { USES_API } from "@/lib/mode";
import type { Patient } from "@/lib/vitals/types";
import { useCaseloadStore } from "@/stores/caseload";
import { useSession } from "@/stores/session";

export function useCaseload() {
  const clinician = useSession((state) => state.clinician);
  const loaded = useCaseloadStore((state) => state.patients);

  return useMemo(() => {
    const patients = USES_API
      ? clinician
        ? (loaded ?? [])
        : []
      : listPatientsFor(clinician?.id ?? null);
    return {
      clinician,
      patients,
      groups: groupByRisk(patients),
      loading: USES_API && clinician !== null && loaded === null,
    };
  }, [clinician, loaded]);
}

export function findPatient(patientId: string): Patient | null {
  if (USES_API) {
    return useCaseloadStore.getState().patients?.find((patient) => patient.id === patientId) ?? null;
  }
  return findPatientFor(useSession.getState().clinician?.id ?? null, patientId);
}
