import type { ReactNode } from "react";
import type { Deployment, View } from "../api";

export default function ScopeBar({
  view,
  deployments,
  alertCount,
  children,
}: {
  view: View;
  deployments: Deployment[];
  alertCount: number;
  children?: ReactNode;
}) {
  const nameById = Object.fromEntries(deployments.map((d) => [d.id, d.name]));
  const totalKnown = deployments.length;

  if (view.kind === "admin") {
    return (
      <div className="scope-bar">
        <span className="scope-pill scope-all">ALL</span>
        <div className="scope-text">
          <div>
            <b>{view.name}</b> · admin
          </div>
          <div className="scope-meta">
            Watching every deployment ({totalKnown}) · {alertCount.toLocaleString()} active alerts
          </div>
        </div>
        {children ? <div className="scope-actions">{children}</div> : null}
      </div>
    );
  }

  if (view.deployments.length === 0) {
    return (
      <div className="scope-bar empty-scope">
        <span className="scope-pill scope-warn">!</span>
        <div className="scope-text">
          <div>
            <b>{view.name}</b> · regular
          </div>
          <div className="scope-meta">
            No deployments selected — click the view badge to add some.
          </div>
        </div>
        {children ? <div className="scope-actions">{children}</div> : null}
      </div>
    );
  }

  return (
    <div className="scope-bar">
      <span className="scope-pill scope-count">{view.deployments.length}</span>
      <div className="scope-text">
        <div>
          <b>{view.name}</b> · regular ·{" "}
          <span className="scope-meta">{alertCount.toLocaleString()} active alerts</span>
        </div>
        <div className="scope-chips">
          {view.deployments.map((id) => (
            <span className="scope-chip" key={id} title={id}>
              {nameById[id] ?? id}
            </span>
          ))}
        </div>
      </div>
      {children ? <div className="scope-actions">{children}</div> : null}
    </div>
  );
}
