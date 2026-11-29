"use client";

import { Pause, Play } from "lucide-react";
import { button } from "@/components/ui/button";
import { StatusDot } from "@/components/ui/status";
import { cn } from "@/lib/cn";
import { USES_API } from "@/lib/mode";
import { FEED_INTERVAL_MS, useFeed } from "@/stores/feed";

const pill = "hidden h-9 items-center gap-2 rounded-full border border-line bg-inset px-3 text-xs text-ink-muted sm:flex";

function ServiceIndicator() {
  const connection = useFeed((state) => state.connection);
  return (
    <p className={pill} aria-live="polite">
      <StatusDot status={connection === "reconnecting" ? "warning" : "normal"} muted={connection === "connecting"} />
      {connection === "connecting"
        ? "Connecting…"
        : connection === "reconnecting"
          ? "Reconnecting to the service…"
          : "Live · Smart Vitals service"}
    </p>
  );
}

function SimulationIndicator() {
  const running = useFeed((state) => state.running);
  const connected = useFeed((state) => Object.keys(state.patients).length > 0);
  const setRunning = useFeed((state) => state.setRunning);

  return (
    <div className="flex items-center gap-1">
      <p className={cn(pill)} aria-live="polite">
        <StatusDot status="normal" muted={!(running && connected)} />
        {!connected
          ? "Connecting…"
          : running
            ? `Live · a reading every ${FEED_INTERVAL_MS / 1000} s`
            : "Feed paused"}
      </p>
      <button
        type="button"
        disabled={!connected}
        onClick={() => setRunning(!running, Date.now())}
        aria-label={running ? "Pause the live feed" : "Resume the live feed"}
        title={running ? "Pause the live feed" : "Resume the live feed"}
        className={button({ intent: "ghost", size: "icon" })}
      >
        {running ? (
          <Pause className="size-[18px]" aria-hidden="true" />
        ) : (
          <Play className="size-[18px]" aria-hidden="true" />
        )}
      </button>
    </div>
  );
}

export function FeedIndicator() {
  return USES_API ? <ServiceIndicator /> : <SimulationIndicator />;
}
