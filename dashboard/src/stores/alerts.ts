import { create } from "zustand";
import { showNotice } from "@/components/ui/notice";
import { api } from "@/lib/api/client";
import { alertChanges, toTimeOrNull } from "@/lib/api/convert";
import type { ApiAlert } from "@/lib/api/types";
import { USES_API } from "@/lib/mode";
import {
  carryOverOpen,
  dueForEscalation,
  processReading,
  type Alert,
  type AlertEvent,
  type EpisodeTracker,
} from "@/lib/vitals/alerts";
import type { Classification } from "@/lib/vitals/rules";
import type { Reading } from "@/lib/vitals/types";

type Listener = (event: AlertEvent) => void;
const listeners = new Set<Listener>();
const pendingAcknowledgements = new Set<string>();

export function onAlertEvent(listener: Listener): () => void {
  listeners.add(listener);
  return () => listeners.delete(listener);
}

function emit(event: AlertEvent) {
  listeners.forEach((listener) => listener(event));
}

function keepPending(next: Alert[], current: Alert[]): Alert[] {
  if (pendingAcknowledgements.size === 0) return next;
  const local = new Map(current.map((alert) => [alert.id, alert]));
  return next.map((alert) => {
    const mine = local.get(alert.id);
    if (!mine || !pendingAcknowledgements.has(alert.id) || alert.acknowledgedAt !== null) return alert;
    return { ...alert, acknowledgedAt: mine.acknowledgedAt, acknowledgedBy: mine.acknowledgedBy };
  });
}

function sameAlert(a: Alert, b: Alert): boolean {
  return (
    a.id === b.id &&
    a.acknowledgedAt === b.acknowledgedAt &&
    a.acknowledgedBy === b.acknowledgedBy &&
    a.escalatedAt === b.escalatedAt &&
    a.resolvedAt === b.resolvedAt &&
    a.readingCount === b.readingCount &&
    a.lastCriticalAt === b.lastCriticalAt
  );
}

function sameList(a: Alert[], b: Alert[]): boolean {
  return a.length === b.length && a.every((alert, index) => sameAlert(alert, b[index]));
}

function newestFirst(alerts: Alert[]): Alert[] {
  return [...alerts].sort((a, b) => b.startedAt - a.startedAt);
}

interface AlertStore {
  alerts: Alert[];
  trackers: Record<string, EpisodeTracker>;
  process: (reading: Reading, classification: Classification, receivedAt: number, historical: boolean) => void;
  escalate: (now: number) => void;
  carryOver: (now: number) => void;
  acknowledge: (alertId: string, by: string, at: number) => void;
  acknowledgeAllFor: (patientId: string, by: string, at: number) => void;
  replace: (alerts: Alert[]) => void;
  syncOpen: (open: Alert[]) => boolean;
  clear: () => void;
}

export const useAlerts = create<AlertStore>()((set, get) => ({
  alerts: [],
  trackers: {},

  process: (reading, classification, receivedAt, historical) => {
    const { alerts, trackers } = get();
    const tracker = trackers[reading.patientId] ?? { openAlertId: null, calmStreak: 0 };
    const result = processReading(alerts, tracker, reading, classification, receivedAt, historical);
    if (result.alerts === alerts && result.tracker === tracker) return;
    set({
      alerts: result.alerts,
      trackers: { ...trackers, [reading.patientId]: result.tracker },
    });
    if (result.event && !historical) emit(result.event);
  },

  escalate: (now) => {
    const due = dueForEscalation(get().alerts, now);
    if (due.length === 0) return;
    const ids = new Set(due.map((alert) => alert.id));
    const alerts = get().alerts.map((alert) =>
      ids.has(alert.id) ? { ...alert, escalatedAt: now } : alert,
    );
    set({ alerts });
    for (const alert of alerts) {
      if (ids.has(alert.id)) emit({ type: "escalated", alert });
    }
  },

  carryOver: (now) => {
    const { alerts, carried } = carryOverOpen(get().alerts, now);
    if (carried.length === 0) return;
    set({ alerts });
    for (const alert of carried) emit({ type: "raised", alert });
  },

  acknowledge: (alertId, by, at) => {
    set((state) => ({
      alerts: state.alerts.map((alert) =>
        alert.id === alertId && alert.acknowledgedAt === null
          ? { ...alert, acknowledgedAt: at, acknowledgedBy: by }
          : alert,
      ),
    }));
    if (!USES_API) return;

    pendingAcknowledgements.add(alertId);
    api<ApiAlert>(`alerts/${alertId}/acknowledge`, { method: "POST" })
      .then((saved) => {
        set((state) => ({
          alerts: state.alerts.map((alert) =>
            alert.id === alertId
              ? {
                  ...alert,
                  acknowledgedAt: toTimeOrNull(saved.acknowledged_at),
                  acknowledgedBy: saved.acknowledged_by_name ?? saved.acknowledged_by,
                }
              : alert,
          ),
        }));
      })
      .catch((error: unknown) => {
        set((state) => ({
          alerts: state.alerts.map((alert) =>
            alert.id === alertId ? { ...alert, acknowledgedAt: null, acknowledgedBy: null } : alert,
          ),
        }));
        const reason = error instanceof Error ? error.message : "please try again";
        showNotice(`The alert could not be acknowledged: ${reason}`, "problem");
      })
      .finally(() => pendingAcknowledgements.delete(alertId));
  },

  acknowledgeAllFor: (patientId, by, at) =>
    set((state) => ({
      alerts: state.alerts.map((alert) =>
        alert.patientId === patientId && alert.acknowledgedAt === null && alert.resolvedAt === null
          ? { ...alert, acknowledgedAt: at, acknowledgedBy: by }
          : alert,
      ),
    })),

  replace: (next) => {
    const before = get().alerts;
    const alerts = keepPending(newestFirst(next), before);
    if (!sameList(before, alerts)) set({ alerts });
    alertChanges(before, alerts).forEach(emit);
  },

  syncOpen: (open) => {
    const before = get().alerts;
    const incoming = new Map(open.map((alert) => [alert.id, alert]));
    const known = new Set(before.map((alert) => alert.id));
    const missing = before.some((alert) => alert.resolvedAt === null && !incoming.has(alert.id));
    const merged = [
      ...open.filter((alert) => !known.has(alert.id)),
      ...before.map((alert) => incoming.get(alert.id) ?? alert),
    ];
    const alerts = keepPending(newestFirst(merged), before);
    if (!sameList(before, alerts)) set({ alerts });
    alertChanges(before, alerts).forEach(emit);
    return missing;
  },

  clear: () => set({ alerts: [], trackers: {} }),
}));
