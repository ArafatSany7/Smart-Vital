"use client";

import { useEffect } from "react";
import { useCaseload } from "@/hooks/use-caseload";
import { startApiFeed } from "@/lib/api/engine";
import { USES_API } from "@/lib/mode";
import { FEED_INTERVAL_MS, useFeed } from "@/stores/feed";
import { useSession } from "@/stores/session";

function SimulatedFeed() {
  const { patients } = useCaseload();
  const key = patients.map((patient) => patient.id).join(",");

  useEffect(() => {
    if (!key) return;
    const { connect, tick, disconnect } = useFeed.getState();
    connect(key.split(","), Date.now());
    const timer = window.setInterval(() => tick(Date.now()), FEED_INTERVAL_MS);
    return () => {
      window.clearInterval(timer);
      disconnect();
    };
  }, [key]);

  return null;
}

function ServiceFeed() {
  const clinicianId = useSession((state) => (state.hydrated ? (state.clinician?.id ?? null) : null));

  useEffect(() => {
    if (!clinicianId) return;
    return startApiFeed();
  }, [clinicianId]);

  return null;
}

export function FeedEngine() {
  return USES_API ? <ServiceFeed /> : <SimulatedFeed />;
}
