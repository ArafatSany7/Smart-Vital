"use client";

import { MotionConfig } from "motion/react";
import { useEffect, type ReactNode } from "react";
import { ThemeProvider } from "@/components/theme-provider";
import { api, ApiError, onUnauthorized } from "@/lib/api/client";
import { USES_API } from "@/lib/mode";
import type { Clinician } from "@/lib/vitals/types";
import { useSession } from "@/stores/session";
import { useThresholdStore } from "@/stores/thresholds";

async function confirmSession() {
  try {
    const clinician = await api<Clinician>("me");
    useSession.setState({ clinician });
  } catch (error) {
    if (error instanceof ApiError && error.status === 401) useSession.setState({ clinician: null });
  }
}

function SessionHydrator() {
  useEffect(() => {
    const stop = onUnauthorized(() => useSession.getState().expire());
    void (async () => {
      await useSession.persist.rehydrate();
      if (USES_API) await confirmSession();
      else await useThresholdStore.persist.rehydrate();
      useSession.setState({ hydrated: true });
    })();
    return stop;
  }, []);
  return null;
}

export function Providers({ children }: { children: ReactNode }) {
  return (
    <ThemeProvider>
      <MotionConfig reducedMotion="user">
        <SessionHydrator />
        {children}
      </MotionConfig>
    </ThemeProvider>
  );
}
