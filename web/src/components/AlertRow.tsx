import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import type { Alert } from "../api";
import { fetchMyFeedback, submitFeedback } from "../api";
import { useView } from "../view";
import { formatInTz, useTz } from "../tz";

function severityClass(sev: string): string {
  if (sev === "critical") return "row-sev-critical";
  if (sev === "high") return "row-sev-high";
  return "row-sev-low";
}

export default function AlertRow({ alert }: { alert: Alert }) {
  const { view } = useView();
  const viewName = view?.name ?? "admin";
  const { tz } = useTz();
  const qc = useQueryClient();

  // Single shared query keyed by view — all rows on the page reuse one fetch.
  const { data: allFeedback = {} } = useQuery({
    queryKey: ["feedback-me", viewName],
    queryFn: () => fetchMyFeedback(viewName),
    staleTime: 30_000,
  });

  const current = allFeedback[alert.id];

  const mutation = useMutation({
    mutationFn: (useful: boolean) => submitFeedback(viewName, alert.id, useful),
    onSuccess: (resp) => {
      qc.setQueryData<Record<string, boolean>>(["feedback-me", viewName], (prev) => ({
        ...(prev ?? {}),
        [alert.id]: resp.useful,
      }));
      qc.invalidateQueries({ queryKey: ["metrics", viewName] });
    },
  });

  return (
    <tr className={severityClass(alert.severity)}>
      <td className="col-time">{formatInTz(alert.fired_at, tz)}</td>
      <td className="col-deployment">{alert.deployment_id}</td>
      <td className="col-alarm">
        <div className="alarm-id">{alert.alarm_id}</div>
        {alert.entity_value ? (
          <div className="alarm-sub">
            {alert.entity_type}: {alert.entity_value}
          </div>
        ) : null}
      </td>
      <td className="col-source">
        <span className="badge source">{alert.source}</span>
      </td>
      <td className="col-link">
        {alert.context_url ? (
          <a href={alert.context_url} target="_blank" rel="noreferrer">
            Open ↗
          </a>
        ) : (
          <span className="muted">—</span>
        )}
      </td>
      <td className="col-feedback">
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
      </td>
    </tr>
  );
}
