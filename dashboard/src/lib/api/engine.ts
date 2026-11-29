import { useAlerts } from "@/stores/alerts";
import { useCaseloadStore } from "@/stores/caseload";
import { useFeed } from "@/stores/feed";
import { useThresholdStore, type ThresholdOverride } from "@/stores/thresholds";
import { overrideFrom } from "./actions";
import { api, ApiError } from "./client";
import { toAlert, toPatient, toTime } from "./convert";
import { foldFeed } from "./live-feed";
import type { ApiAlert, ApiFeed, ApiHealth, ApiPatient } from "./types";

export const POLL_MS = 1000;
const RECENT_READINGS = 200;
const MAX_WAIT_MS = 10_000;

function overridesOf(patients: ApiPatient[]): Record<string, ThresholdOverride> {
  const overrides: Record<string, ThresholdOverride> = {};
  for (const patient of patients) {
    const override = overrideFrom({
      limits: patient.limits,
      changed: patient.custom_thresholds,
      updatedBy: patient.thresholds_updated_by_name,
      updatedAt: patient.thresholds_updated_at,
    });
    if (override) overrides[patient.id] = override;
  }
  return overrides;
}

export function startApiFeed(): () => void {
  let stopped = false;
  let timer: number | undefined;
  let cursor: number | null = null;
  let connectedAt = 0;
  let failures = 0;
  let refreshing = false;

  const offsetOf = (serverTime: string) => Date.now() - toTime(serverTime);

  async function load() {
    const [health, patients, recent, alerts] = await Promise.all([
      api<ApiHealth>("health"),
      api<ApiPatient[]>("patients"),
      api<ApiFeed>(`feed/recent?per_patient=${RECENT_READINGS}`),
      api<ApiAlert[]>("alerts?limit=100"),
    ]);
    if (stopped) return;
    connectedAt = toTime(recent.server_time);
    useCaseloadStore.getState().setPatients(patients.map(toPatient));
    useThresholdStore.getState().replaceAll(overridesOf(patients));
    useFeed.setState({
      patients: foldFeed({}, recent.readings, recent.patients, offsetOf(recent.server_time)),
      criticalThreshold: health.model ? health.critical_threshold : null,
    });
    useAlerts.getState().replace(alerts.map((alert) => toAlert(alert, connectedAt)));
    cursor = recent.cursor;
  }

  function refreshAlerts() {
    if (refreshing) return;
    refreshing = true;
    api<ApiAlert[]>("alerts?limit=100")
      .then((alerts) => {
        if (!stopped) useAlerts.getState().replace(alerts.map((alert) => toAlert(alert, connectedAt)));
      })
      .catch(() => undefined)
      .finally(() => {
        refreshing = false;
      });
  }

  async function poll() {
    const feed = await api<ApiFeed>(`feed?after=${cursor}`);
    if (stopped) return;
    cursor = feed.cursor;
    useFeed.setState({
      patients: foldFeed(useFeed.getState().patients, feed.readings, feed.patients, offsetOf(feed.server_time)),
    });
    const resolved = useAlerts.getState().syncOpen(feed.open_alerts.map((alert) => toAlert(alert, connectedAt)));
    if (resolved) refreshAlerts();
  }

  async function step() {
    try {
      if (cursor === null) await load();
      else await poll();
      failures = 0;
      if (!stopped && useFeed.getState().connection !== "live") useFeed.setState({ connection: "live" });
    } catch (error) {
      if (stopped || (error instanceof ApiError && error.status === 401)) return;
      failures += 1;
      useFeed.setState({ connection: "reconnecting" });
    }
    if (stopped) return;
    const wait = failures === 0 ? POLL_MS : Math.min(POLL_MS * 2 ** failures, MAX_WAIT_MS);
    timer = window.setTimeout(step, wait);
  }

  useFeed.setState({ connection: "connecting", running: true, pausedAt: null });
  void step();

  return () => {
    stopped = true;
    window.clearTimeout(timer);
    useFeed.setState({ patients: {}, connection: "connecting" });
    useAlerts.getState().clear();
    useCaseloadStore.getState().clear();
    useThresholdStore.getState().replaceAll({});
  };
}
