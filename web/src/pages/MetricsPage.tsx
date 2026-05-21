import { useQuery } from "@tanstack/react-query";
import { fetchMetrics, type AlarmStat, type CountBucket, type DeploymentStat } from "../api";
import { useView } from "../view";

function Card({ label, value, sub }: { label: string; value: string | number; sub?: string }) {
  return (
    <div className="metric-card">
      <div className="metric-label">{label}</div>
      <div className="metric-value">{value}</div>
      {sub ? <div className="metric-sub">{sub}</div> : null}
    </div>
  );
}

function Breakdown({ title, rows }: { title: string; rows: CountBucket[] }) {
  const max = Math.max(1, ...rows.map((r) => r.count));
  return (
    <div className="breakdown">
      <h3>{title}</h3>
      {rows.length === 0 ? (
        <div className="empty">(no data)</div>
      ) : (
        rows.map((r) => (
          <div className="row" key={r.key}>
            <div className="row-label">{r.key}</div>
            <div className="row-bar">
              <div className="row-bar-fill" style={{ width: `${(r.count / max) * 100}%` }} />
            </div>
            <div className="row-count">{r.count}</div>
          </div>
        ))
      )}
    </div>
  );
}

function DeploymentTable({ rows }: { rows: DeploymentStat[] }) {
  if (rows.length === 0) return <div className="empty">(no deployments)</div>;
  return (
    <table className="alert-table">
      <thead>
        <tr>
          <th>Deployment</th>
          <th className="num">Alerts</th>
        </tr>
      </thead>
      <tbody>
        {rows.map((r) => (
          <tr key={r.deployment_id}>
            <td>{r.deployment_id}</td>
            <td className="num">{r.fires}</td>
          </tr>
        ))}
      </tbody>
    </table>
  );
}

function AlarmStatTable({ rows, emptyMsg }: { rows: AlarmStat[]; emptyMsg: string }) {
  if (rows.length === 0) return <div className="empty">{emptyMsg}</div>;
  return (
    <table className="alert-table">
      <thead>
        <tr>
          <th>Alarm</th>
          <th className="num">👍</th>
          <th className="num">👎</th>
          <th className="num">Useful%</th>
          <th className="num">Fires</th>
        </tr>
      </thead>
      <tbody>
        {rows.map((r) => (
          <tr key={r.alarm_id}>
            <td>{r.alarm_id}</td>
            <td className="num">{r.useful_votes}</td>
            <td className="num">{r.not_useful_votes}</td>
            <td className="num">
              {r.usefulness_ratio === null ? "—" : `${Math.round(r.usefulness_ratio * 100)}%`}
            </td>
            <td className="num">{r.fires}</td>
          </tr>
        ))}
      </tbody>
    </table>
  );
}

export default function MetricsPage() {
  const { view } = useView();
  const viewName = view?.name ?? "admin";

  const { data, isLoading, error } = useQuery({
    queryKey: ["metrics", viewName],
    queryFn: () => fetchMetrics(viewName),
  });

  if (isLoading) return <div className="empty">Loading…</div>;
  if (error || !data) return <div className="empty">Failed to load metrics.</div>;

  const ratioPct =
    data.usefulness_ratio !== null ? `${Math.round(data.usefulness_ratio * 100)}%` : "—";

  const scopeLabel =
    data.view_kind === "admin"
      ? "all deployments (admin)"
      : data.scoped_deployments.length === 0
      ? "no deployments selected"
      : `${data.scoped_deployments.length} deployment${data.scoped_deployments.length === 1 ? "" : "s"}`;

  return (
    <>
      <div className="muted" style={{ marginBottom: 12 }}>
        View: <b>{data.view}</b> — scope: {scopeLabel}
      </div>

      <div className="metric-grid">
        <Card label="Total alerts" value={data.total_alerts} />
        <Card
          label="Feedback (this view)"
          value={data.feedback_total}
          sub={`${data.feedback_useful} useful · ${data.feedback_not_useful} not`}
        />
        <Card label="Usefulness ratio" value={ratioPct} />
        <Card
          label="Weekly active users"
          value={data.weekly_active_users}
          sub="adoption signal"
        />
        <Card label="Page views (7d)" value={data.page_views_7d} />
      </div>

      <h3 className="section-title">Per-view stats</h3>
      <div className="breakdowns">
        <div className="breakdown">
          <h3>Top deployments by alerts</h3>
          <DeploymentTable rows={data.top_deployments_by_alerts} />
        </div>
        <div className="breakdown">
          <h3>Most useful alarms</h3>
          <AlarmStatTable
            rows={data.most_useful_alarms}
            emptyMsg="No 👍 votes from this view yet."
          />
        </div>
        <div className="breakdown">
          <h3>Worst-rated alarms</h3>
          <AlarmStatTable
            rows={data.least_useful_alarms}
            emptyMsg="No 👎 votes from this view yet."
          />
        </div>
      </div>

      <h3 className="section-title">Distributions</h3>
      <div className="breakdowns">
        <Breakdown title="By source" rows={data.by_source} />
        <Breakdown title="By severity" rows={data.by_severity} />
        <Breakdown title="By deployment" rows={data.by_deployment} />
        <Breakdown title="Top alarms" rows={data.top_alarms} />
      </div>
    </>
  );
}
