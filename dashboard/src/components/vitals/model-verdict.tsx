import { cn } from "@/lib/cn";
import { formatPercent } from "@/lib/vitals/display";
import type { Classification, Probabilities } from "@/lib/vitals/rules";
import { verdictText } from "@/lib/vitals/verdict";

const SEGMENTS: { key: keyof Probabilities; label: string; fill: string }[] = [
  { key: "normal", label: "Normal", fill: "bg-normal-solid" },
  { key: "warning", label: "Warning", fill: "bg-warning-solid" },
  { key: "critical", label: "Critical", fill: "bg-critical-solid" },
];

export function ModelVerdict({
  classification,
  threshold,
  dimmed = false,
}: {
  classification: Classification;
  threshold: number | null;
  dimmed?: boolean;
}) {
  const p = classification.probabilities;
  const text = verdictText(classification, threshold);
  if (!p || !text) return null;
  const summary = SEGMENTS.map((segment) => `${segment.label} ${formatPercent(p[segment.key])}`).join(", ");

  return (
    <div className={cn("mt-4 rounded-xl border border-line bg-inset/60 p-3", dimmed && "opacity-50")}>
      <p className="text-xs font-medium text-ink-subtle">
        {classification.method === "red_flag" ? "Decided by a red flag" : "Decided by the model"}
      </p>
      <div className="mt-2 flex h-2 overflow-hidden rounded-full bg-line" role="img" aria-label={`Model: ${summary}`}>
        {SEGMENTS.map((segment) => (
          <span
            key={segment.key}
            className={cn(segment.fill, "transition-[width] duration-500 ease-out motion-reduce:transition-none")}
            style={{ width: `${p[segment.key] * 100}%` }}
          />
        ))}
      </div>
      <p className="numeric mt-1.5 flex justify-between gap-2 text-[11px] text-ink-muted" aria-hidden="true">
        {SEGMENTS.map((segment) => (
          <span key={segment.key}>
            {segment.label} {formatPercent(p[segment.key])}
          </span>
        ))}
      </p>
      <p className="mt-2 text-xs text-ink-muted">{text}</p>
    </div>
  );
}
