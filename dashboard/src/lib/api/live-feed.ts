import { emptyFeed, insertSorted, type PatientFeed } from "@/lib/vitals/feed";
import { VITAL_KEYS } from "@/lib/vitals/validate";
import { toClassification, toHistoryEntry, toTime } from "./convert";
import type { ApiPatientSummary, ApiReading } from "./types";

export function foldReading(feed: PatientFeed, incoming: ApiReading): PatientFeed {
  const classification = toClassification(incoming);
  const entry = toHistoryEntry(incoming, classification);
  const at = entry.reading.timestamp;
  if (feed.history.some((known) => known.reading.timestamp === at)) return feed;

  const history = insertSorted(feed.history, entry);
  const newest = feed.latest === null || at > feed.latest.timestamp;
  if (incoming.late || !newest) return { ...feed, history };

  const lastValues = { ...feed.lastValues };
  for (const key of VITAL_KEYS) {
    const value = entry.reading[key];
    if (value !== null) lastValues[key] = { value, at };
  }
  return {
    ...feed,
    history,
    latest: entry.reading,
    classification,
    lastValues,
    latestRejected: entry.rejected,
    lastRejected: entry.rejected.length > 0 ? entry.rejected : feed.lastRejected,
  };
}

export function applySummary(
  feed: PatientFeed,
  summary: ApiPatientSummary,
  offset: number,
): PatientFeed {
  const lastReceivedAt =
    summary.last_received_at === null ? null : toTime(summary.last_received_at) + offset;
  const { duplicates, late, rejected } = summary.handled;
  if (
    feed.lastReceivedAt === lastReceivedAt &&
    feed.duplicates === duplicates &&
    feed.late === late &&
    feed.rejected === rejected
  ) {
    return feed;
  }
  return { ...feed, lastReceivedAt, duplicates, late, rejected };
}

export function foldFeed(
  patients: Record<string, PatientFeed>,
  readings: readonly ApiReading[],
  summaries: readonly ApiPatientSummary[],
  offset: number,
): Record<string, PatientFeed> {
  const next = { ...patients };
  for (const reading of readings) {
    next[reading.patient_id] = foldReading(next[reading.patient_id] ?? emptyFeed(), reading);
  }
  for (const summary of summaries) {
    next[summary.id] = applySummary(next[summary.id] ?? emptyFeed(), summary, offset);
  }
  return next;
}
