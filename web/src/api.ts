const API_BASE = import.meta.env.VITE_API_BASE ?? "http://localhost:8000";

export type Alert = {
  id: string;
  fired_at: string;
  deployment_id: string;
  source: string;
  alarm_id: string;
  severity: "low" | "high" | "critical" | string;
  entity_type: string | null;
  entity_value: string | null;
  metric_name: string | null;
  metric_value: number | null;
  metric_threshold: number | null;
  context_url: string | null;
  status: string;
};

export type Deployment = {
  id: string;
  name: string;
  region: string;
  project: string;
  verifiable_sources: string[];
};

export type AlertFilters = {
  deployment?: string;
  region?: string;
  source?: string;
  alarm_id?: string;
  status?: string;
};

export type Feedback = {
  id: string;
  alert_id: string;
  view: string;
  useful: boolean;
};

export type CountBucket = { key: string; count: number };

export type AlarmStat = {
  alarm_id: string;
  fires: number;
  useful_votes: number;
  not_useful_votes: number;
  usefulness_ratio: number | null;
};

export type DeploymentStat = { deployment_id: string; fires: number };

export type Metrics = {
  view: string;
  view_kind: "admin" | "regular" | string;
  scoped_deployments: string[];
  total_alerts: number;
  by_source: CountBucket[];
  by_severity: CountBucket[];
  by_deployment: CountBucket[];
  top_alarms: CountBucket[];
  feedback_total: number;
  feedback_useful: number;
  feedback_not_useful: number;
  usefulness_ratio: number | null;
  weekly_active_users: number;
  page_views_7d: number;
  top_deployments_by_alerts: DeploymentStat[];
  most_useful_alarms: AlarmStat[];
  least_useful_alarms: AlarmStat[];
};

export type ViewKind = "admin" | "regular";
export type View = {
  name: string;
  kind: ViewKind;
  deployments: string[];
  created_at: string;
};

export type VerifyRow = {
  alarm_id: string;
  entity: string | null;
  fired_at: string | null;
  context_url: string | null;
};

export type ByAlarm = {
  alarm_id: string;
  grafana_count: number;
  db_count: number;
  delta: number;
};

export type Verify = {
  deployment: string;
  checked_at: string;
  grafana_total: number;
  db_total: number;
  delta: number;
  missing_in_db: VerifyRow[];
  missing_in_grafana: VerifyRow[];
  by_alarm: ByAlarm[];
};

function qs(params: Record<string, string | undefined>): string {
  const entries = Object.entries(params).filter(([, v]) => v !== undefined && v !== "");
  if (!entries.length) return "";
  return "?" + new URLSearchParams(entries as [string, string][]).toString();
}

function viewHeaders(viewName: string, json = true): HeadersInit {
  const h: Record<string, string> = { "X-View": viewName };
  if (json) h["Content-Type"] = "application/json";
  return h;
}

// --- views ---

export async function fetchViews(): Promise<View[]> {
  const resp = await fetch(`${API_BASE}/api/views`);
  if (!resp.ok) throw new Error(`views fetch failed: ${resp.status}`);
  return resp.json();
}

export async function createView(name: string, deployments: string[]): Promise<View> {
  const resp = await fetch(`${API_BASE}/api/views`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ name, deployments }),
  });
  if (!resp.ok) {
    const text = await resp.text();
    throw new Error(`create view failed: ${resp.status} ${text}`);
  }
  return resp.json();
}

export async function updateView(name: string, deployments: string[]): Promise<View> {
  const resp = await fetch(`${API_BASE}/api/views/${encodeURIComponent(name)}`, {
    method: "PATCH",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ deployments }),
  });
  if (!resp.ok) {
    const text = await resp.text();
    throw new Error(`update view failed: ${resp.status} ${text}`);
  }
  return resp.json();
}

export async function deleteView(name: string): Promise<void> {
  const resp = await fetch(`${API_BASE}/api/views/${encodeURIComponent(name)}`, {
    method: "DELETE",
  });
  if (!resp.ok) throw new Error(`delete view failed: ${resp.status}`);
}

// --- alerts / metrics / handover (view-scoped) ---

export async function fetchAlerts(filters: AlertFilters = {}): Promise<Alert[]> {
  const resp = await fetch(`${API_BASE}/api/alerts${qs(filters)}`);
  if (!resp.ok) throw new Error(`alerts fetch failed: ${resp.status}`);
  return resp.json();
}

export async function fetchDeployments(): Promise<Deployment[]> {
  const resp = await fetch(`${API_BASE}/api/deployments`);
  if (!resp.ok) throw new Error(`deployments fetch failed: ${resp.status}`);
  return resp.json();
}

export type MyAlertsCounts = {
  needs_review: number;
  snoozed: number;
  graded: number;
};

export type MyAlerts = {
  counts: MyAlertsCounts;
  needs_review: Alert[];
  snoozed: Alert[];
  graded: Alert[];
};

export async function fetchMyAlerts(viewName: string): Promise<MyAlerts> {
  const resp = await fetch(`${API_BASE}/api/alerts/mine`, {
    headers: viewHeaders(viewName, false),
  });
  if (!resp.ok) throw new Error(`my alerts fetch failed: ${resp.status}`);
  return resp.json();
}

export async function fetchMetrics(viewName: string): Promise<Metrics> {
  const resp = await fetch(`${API_BASE}/api/metrics`, {
    headers: viewHeaders(viewName, false),
  });
  if (!resp.ok) throw new Error(`metrics fetch failed: ${resp.status}`);
  return resp.json();
}

// --- feedback (view-scoped) ---

export async function submitFeedback(
  viewName: string,
  alertId: string,
  useful: boolean,
): Promise<Feedback> {
  const resp = await fetch(`${API_BASE}/api/alerts/${alertId}/feedback`, {
    method: "POST",
    headers: viewHeaders(viewName),
    body: JSON.stringify({ useful }),
  });
  if (!resp.ok) throw new Error(`feedback failed: ${resp.status}`);
  return resp.json();
}

export async function fetchMyFeedback(viewName: string): Promise<Record<string, boolean>> {
  const resp = await fetch(`${API_BASE}/api/feedback/me`, {
    headers: viewHeaders(viewName, false),
  });
  if (!resp.ok) throw new Error(`feedback/me failed: ${resp.status}`);
  return resp.json();
}

export async function resetMyFeedback(viewName: string): Promise<void> {
  const resp = await fetch(`${API_BASE}/api/feedback/me`, {
    method: "DELETE",
    headers: viewHeaders(viewName, false),
  });
  if (!resp.ok) throw new Error(`reset feedback failed: ${resp.status}`);
}

export type SnoozedPair = {
  deployment_id: string;
  alarm_id: string;
  not_good_votes: number;
};

export type Snoozed = {
  threshold: number;
  pairs: SnoozedPair[];
};

export async function fetchSnoozed(viewName: string): Promise<Snoozed> {
  const resp = await fetch(`${API_BASE}/api/snoozed`, {
    headers: viewHeaders(viewName, false),
  });
  if (!resp.ok) throw new Error(`snoozed fetch failed: ${resp.status}`);
  return resp.json();
}

// --- verify (admin only, no view scoping needed) ---

export type VerifySource = "grafana" | "prometheus";

export async function fetchVerify(
  deploymentId: string,
  source: VerifySource = "grafana",
): Promise<Verify> {
  const path =
    source === "prometheus"
      ? `/api/verify/prometheus/${encodeURIComponent(deploymentId)}`
      : `/api/verify/${encodeURIComponent(deploymentId)}`;
  const resp = await fetch(`${API_BASE}${path}`);
  if (!resp.ok) {
    const text = await resp.text();
    throw new Error(`verify failed: ${resp.status} ${text}`);
  }
  return resp.json();
}

// --- ui events (no view needed; view-aware logging is added at backend later) ---

export async function trackEvent(viewName: string, event: string, path?: string): Promise<void> {
  try {
    await fetch(`${API_BASE}/api/events`, {
      method: "POST",
      headers: viewHeaders(viewName),
      body: JSON.stringify({ event, path }),
      keepalive: true,
    });
  } catch {
    /* non-fatal */
  }
}
