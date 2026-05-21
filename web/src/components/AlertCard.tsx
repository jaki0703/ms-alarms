import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import type { Alert } from "../api";
import { fetchMyFeedback, submitFeedback } from "../api";
import { useUser } from "../user";

function sevClass(sev: string): string {
  if (sev === "critical") return "badge sev-critical";
  if (sev === "high") return "badge sev-high";
  return "badge sev-low";
}

function formatTime(iso: string): string {
  const d = new Date(iso);
  return d.toLocaleString();
}

export default function AlertCard({ alert }: { alert: Alert }) {
  const { userId } = useUser();
  const qc = useQueryClient();

  // One query for all of this user's feedback, keyed on userId alone. React
  // Query dedupes across every AlertCard on the page, so 500 cards = 1 fetch.
  const { data: allFeedback = {} } = useQuery({
    queryKey: ["feedback-me", userId],
    queryFn: () => fetchMyFeedback(userId),
    staleTime: 30_000,
  });

  const current = allFeedback[alert.id];

  const mutation = useMutation({
    mutationFn: (useful: boolean) => submitFeedback(userId, alert.id, useful),
    onSuccess: (resp) => {
      qc.setQueryData<Record<string, boolean>>(["feedback-me", userId], (prev) => ({
        ...(prev ?? {}),
        [alert.id]: resp.useful,
      }));
      qc.invalidateQueries({ queryKey: ["metrics"] });
    },
  });

  const entity = alert.entity_value ? `${alert.entity_type}: ${alert.entity_value}` : null;
  const metric =
    alert.metric_name && alert.metric_value !== null
      ? `${alert.metric_name} = ${alert.metric_value}${
          alert.metric_threshold !== null ? ` (threshold ${alert.metric_threshold})` : ""
        }`
      : null;

  return (
    <div className="card">
      <div>
        <span className="badge source">{alert.source}</span>
        <span className={sevClass(alert.severity)}>{alert.severity}</span>
      </div>
      <div>
        <div className="alarm-id">{alert.alarm_id}</div>
        <div className="alarm-sub">
          {alert.deployment_id}
          {entity ? ` · ${entity}` : ""} · {formatTime(alert.fired_at)}
        </div>
        {metric ? <div className="metric">{metric}</div> : null}
      </div>
      <div className="card-actions">
        {alert.context_url ? (
          <a href={alert.context_url} target="_blank" rel="noreferrer">
            Grafana ↗
          </a>
        ) : null}
        <button
          className={`fb-btn ${current === true ? "active" : ""}`}
          disabled={mutation.isPending}
          onClick={() => mutation.mutate(true)}
          title="Mark useful"
        >
          👍
        </button>
        <button
          className={`fb-btn ${current === false ? "active" : ""}`}
          disabled={mutation.isPending}
          onClick={() => mutation.mutate(false)}
          title="Mark not useful"
        >
          👎
        </button>
      </div>
    </div>
  );
}
