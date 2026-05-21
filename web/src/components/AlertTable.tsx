import type { Alert } from "../api";
import AlertRow from "./AlertRow";

export default function AlertTable({ alerts }: { alerts: Alert[] }) {
  if (alerts.length === 0) {
    return <div className="empty">No active alerts for the current filters.</div>;
  }
  return (
    <table className="alert-table">
      <thead>
        <tr>
          <th className="col-time">Time</th>
          <th className="col-deployment">Deployment</th>
          <th className="col-alarm">Alarm</th>
          <th className="col-source">Source</th>
          <th className="col-link">Link</th>
          <th className="col-feedback">Feedback</th>
        </tr>
      </thead>
      <tbody>
        {alerts.map((a) => (
          <AlertRow key={a.id} alert={a} />
        ))}
      </tbody>
    </table>
  );
}
