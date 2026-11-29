"use client";

import { FlaskConical } from "lucide-react";
import { useEffect, useState } from "react";
import { Button } from "@/components/ui/button";
import { showNotice } from "@/components/ui/notice";
import { simulateDeterioration } from "@/lib/api/actions";
import { USES_API } from "@/lib/mode";
import { useFeed } from "@/stores/feed";

const BUSY_MS = 30_000;

export function SimulateButton({ patientId }: { patientId: string }) {
  const deteriorate = useFeed((state) => state.deteriorate);
  const running = useFeed((state) => state.running);
  const [busy, setBusy] = useState(false);
  const [sending, setSending] = useState(false);

  useEffect(() => {
    if (!busy) return;
    const timer = window.setTimeout(() => setBusy(false), BUSY_MS);
    return () => window.clearTimeout(timer);
  }, [busy]);

  async function start() {
    if (!USES_API) {
      deteriorate(patientId);
      setBusy(true);
      return;
    }
    setSending(true);
    const result = await simulateDeterioration(patientId);
    setSending(false);
    if (result.ok) setBusy(true);
    else showNotice(`Could not start the simulation: ${result.error}`, "problem");
  }

  return (
    <Button
      intent="ghost"
      size="sm"
      disabled={busy || sending || !running}
      title="Demo control. Makes this simulated patient deteriorate over the next few readings, so you can show an alert."
      onClick={() => void start()}
    >
      <FlaskConical className="size-4" aria-hidden="true" />
      {busy ? "Deteriorating…" : "Simulate deterioration"}
    </Button>
  );
}
