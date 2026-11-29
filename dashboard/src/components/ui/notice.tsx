"use client";

import { Check, CircleAlert, X } from "lucide-react";
import { toast } from "sonner";
import { cn } from "@/lib/cn";

type Tone = "done" | "problem";

function Notice({ text, tone, onClose }: { text: string; tone: Tone; onClose: () => void }) {
  const Icon = tone === "done" ? Check : CircleAlert;
  return (
    <div
      role={tone === "done" ? "status" : "alert"}
      className="flex w-[min(380px,calc(100vw-2rem))] items-center gap-3 glass-pop rounded-2xl border border-line px-4 py-3 text-sm text-ink"
    >
      <Icon
        className={cn("size-4 shrink-0", tone === "done" ? "text-accent" : "text-critical")}
        aria-hidden="true"
      />
      <span className="flex-1">{text}</span>
      <button
        type="button"
        onClick={onClose}
        aria-label="Close"
        className="flex size-7 cursor-pointer items-center justify-center rounded-lg text-ink-subtle hover:bg-inset hover:text-ink"
      >
        <X className="size-4" aria-hidden="true" />
      </button>
    </div>
  );
}

export function showNotice(text: string, tone: Tone = "done") {
  toast.custom((id) => <Notice text={text} tone={tone} onClose={() => toast.dismiss(id)} />, {
    duration: tone === "done" ? 4000 : 8000,
  });
}
