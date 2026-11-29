import { formatPercent } from "./display";
import type { Classification } from "./rules";

export const LATE_DELIVERY_MS = 10_000;

export function verdictText(classification: Classification, threshold: number | null): string | null {
  const p = classification.probabilities;
  if (!p || !classification.method || classification.method === "rule") return null;
  if (classification.method === "red_flag") {
    return `One vital alone is severe enough to make this Critical (NEWS2 red flag). The model alone gave Critical ${formatPercent(p.critical)}.`;
  }
  if (classification.status === "critical") {
    const from = threshold === null ? "" : ` It alerts from ${formatPercent(threshold)}.`;
    return `The model gives a ${formatPercent(p.critical)} chance of Critical.${from}`;
  }
  if (classification.status === "warning") {
    return `The model's most likely answer is Warning (${formatPercent(p.warning)}). Chance of Critical: ${formatPercent(p.critical)}.`;
  }
  return `The model is ${formatPercent(p.normal)} sure this reading is Normal.`;
}

export function deliveryNote(takenAt: number, receivedAt: number | undefined): string | null {
  if (receivedAt === undefined) return null;
  const delay = receivedAt - takenAt;
  if (delay < LATE_DELIVERY_MS) return null;
  return `Delivered ${Math.round(delay / 1000)} s after it was taken`;
}
