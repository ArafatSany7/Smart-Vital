"use client";

import { WifiOff } from "lucide-react";
import { USES_API } from "@/lib/mode";
import { useFeed } from "@/stores/feed";

export function ConnectionBanner() {
  const reconnecting = useFeed((state) => state.connection === "reconnecting");
  if (!USES_API || !reconnecting) return null;

  return (
    <div
      role="alert"
      className="flex items-start gap-3 border-b border-warning-line bg-warning-soft px-4 py-3 text-sm text-warning sm:px-6"
    >
      <WifiOff className="mt-0.5 size-4 shrink-0" aria-hidden="true" />
      <p>
        <span className="font-medium">Cannot reach the Smart Vitals service. Retrying…</span>{" "}
        The values on screen may be out of date. Patients&apos; devices keep checking their
        readings and hold them until the service is back, so no reading is lost.
      </p>
    </div>
  );
}
