import { useState } from "react";
import { useQueries, useQuery, useQueryClient } from "@tanstack/react-query";
import {
  fetchDeployments,
  fetchVerify,
  type ByAlarm,
  type Deployment,
  type Verify,
  type VerifyRow,
  type VerifySource,
} from "../api";
import {
  AlertsPerDeploymentBars,
  SyncPie,
  TopDeltaBars,
} from "../components/VerifyCharts";

const ALL = "__all__";

function Card({ label, value, sub, tone }: { label: string; value: string | number; sub?: string; tone?: "ok" | "warn" | "bad" }) {
  const cls = tone === "ok" ? "metric-card tone-ok" : tone === "warn" ? "metric-card tone-warn" : tone === "bad" ? "metric-card tone-bad" : "metric-card";
  return (
    <div className={cls}>
      <div className="metric-label">{label}</div>
      <div className="metric-value">{value}</div>
      {sub ? <div className="metric-sub">{sub}</div> : null}
    </div>
  );
}

function Rows({ rows }: { rows: VerifyRow[] }) {
  if (rows.length === 0) return <div className="empty">None.</div>;
  return (
    <table className="verify-table">
      <thead>
        <tr>
          <th>Alarm</th>
          <th>Entity</th>
          <th>Fired at</th>
          <th></th>
        </tr>
      </thead>
      <tbody>
        {rows.map((r, i) => (
          <tr key={i}>
            <td>{r.alarm_id}</td>
            <td>{r.entity ?? "—"}</td>
            <td>{r.fired_at ?? "—"}</td>
            <td>
              {r.context_url ? (
                <a href={r.context_url} target="_blank" rel="noreferrer">
                  Open ↗
                </a>
              ) : null}
            </td>
          </tr>
        ))}
      </tbody>
    </table>
  );
}

function AlarmTable({ rows, sourceLabel }: { rows: ByAlarm[]; sourceLabel: string }) {
  return (
    <table className="verify-table">
      <thead>
        <tr>
          <th>Alarm</th>
          <th className="num">{sourceLabel}</th>
          <th className="num">Webapp DB</th>
          <th className="num">Δ</th>
        </tr>
      </thead>
      <tbody>
        {rows.map((r) => (
          <tr key={r.alarm_id} className={r.delta === 0 ? "" : "mismatch"}>
            <td>{r.alarm_id}</td>
            <td className="num">{r.grafana_count}</td>
            <td className="num">{r.db_count}</td>
            <td className="num">{r.delta > 0 ? `+${r.delta}` : r.delta}</td>
          </tr>
        ))}
      </tbody>
    </table>
  );
}

type AllRow = {
  deployment: Deployment;
  status: "loading" | "ok" | "error";
  data?: Verify;
  error?: string;
};

function AllDeploymentsView({
  rows,
  sourceShort,
  onPick,
}: {
  rows: AllRow[];
  sourceShort: string;
  onPick: (id: string) => void;
}) {
  const totals = rows.reduce(
    (acc, r) => {
      if (r.data) {
        acc.src += r.data.grafana_total;
        acc.db += r.data.db_total;
        acc.delta += r.data.delta;
        acc.missingDb += r.data.missing_in_db.length;
        acc.missingSrc += r.data.missing_in_grafana.length;
        if (r.data.delta !== 0 || r.data.missing_in_db.length > 0 || r.data.missing_in_grafana.length > 0) {
          acc.outOfSync += 1;
        } else {
          acc.inSync += 1;
        }
      } else if (r.status === "error") {
        acc.errors += 1;
      } else {
        acc.loading += 1;
      }
      return acc;
    },
    { src: 0, db: 0, delta: 0, missingDb: 0, missingSrc: 0, inSync: 0, outOfSync: 0, loading: 0, errors: 0 },
  );

  const tone = (n: number) => (n === 0 ? "ok" : Math.abs(n) < 5 ? "warn" : "bad");

  return (
    <>
      <div className="metric-grid">
        <Card label={`${sourceShort} now (sum)`} value={totals.src} />
        <Card label="Webapp DB (sum)" value={totals.db} />
        <Card
          label="Aggregate delta"
          value={totals.delta > 0 ? `+${totals.delta}` : totals.delta}
          tone={tone(totals.delta)}
        />
        <Card label="Deployments in sync" value={totals.inSync} tone={totals.outOfSync === 0 ? "ok" : undefined} />
        <Card label="Out of sync" value={totals.outOfSync} tone={tone(totals.outOfSync)} />
        {totals.errors ? <Card label="Errors" value={totals.errors} tone="bad" /> : null}
        {totals.loading ? <Card label="Still loading" value={totals.loading} sub="parallel fetch" /> : null}
      </div>

      <div className="verify-grid">
        <section className="handover-section">
          <h2>Per-deployment summary</h2>
          <table className="verify-table">
            <thead>
              <tr>
                <th>Deployment</th>
                <th className="num">{sourceShort}</th>
                <th className="num">DB</th>
                <th className="num">Δ</th>
                <th className="num">Miss DB</th>
                <th className="num">Miss src</th>
                <th>Status</th>
              </tr>
            </thead>
            <tbody>
              {rows.map((r) => {
                const synced =
                  r.data &&
                  r.data.delta === 0 &&
                  r.data.missing_in_db.length === 0 &&
                  r.data.missing_in_grafana.length === 0;
                const cls = r.status === "error"
                  ? "mismatch"
                  : r.data && !synced
                  ? "mismatch"
                  : "";
                return (
                  <tr
                    key={r.deployment.id}
                    className={cls}
                    style={{ cursor: "pointer" }}
                    onClick={() => onPick(r.deployment.id)}
                    title="Drill into this deployment"
                  >
                    <td>{r.deployment.name}</td>
                    <td className="num">{r.data ? r.data.grafana_total : r.status === "loading" ? "…" : "—"}</td>
                    <td className="num">{r.data ? r.data.db_total : r.status === "loading" ? "…" : "—"}</td>
                    <td className="num">
                      {r.data ? (r.data.delta > 0 ? `+${r.data.delta}` : r.data.delta) : "—"}
                    </td>
                    <td className="num">{r.data ? r.data.missing_in_db.length : "—"}</td>
                    <td className="num">{r.data ? r.data.missing_in_grafana.length : "—"}</td>
                    <td>
                      {r.status === "error" ? (
                        <span title={r.error}>⚠ error</span>
                      ) : r.status === "loading" ? (
                        "checking…"
                      ) : synced ? (
                        "✓ in sync"
                      ) : (
                        "out of sync"
                      )}
                    </td>
                  </tr>
                );
              })}
            </tbody>
          </table>
        </section>

        <div className="verify-side">
          <SyncPie rows={rows} />
          <TopDeltaBars rows={rows} />
          <AlertsPerDeploymentBars rows={rows} sourceShort={sourceShort} />
        </div>
      </div>
    </>
  );
}

export default function VerifyPage() {
  const { data: deployments = [] } = useQuery({
    queryKey: ["deployments"],
    queryFn: fetchDeployments,
    staleTime: 60_000,
  });

  const [source, setSource] = useState<VerifySource>("grafana");
  const [selected, setSelected] = useState<string>("");
  const qc = useQueryClient();

  // Eligibility comes from each deployment's verifiable_sources, populated by
  // the API from deployments.yaml. Adding a new local Grafana = a new entry in
  // the YAML; no UI change needed.
  const eligibleDeployments = deployments.filter((d) =>
    d.verifiable_sources.includes(source),
  );

  const effective = selected || eligibleDeployments[0]?.id || "";
  const showAll = selected === ALL;

  // Single-deployment query (skipped when in "all" mode).
  const { data: single, isFetching: singleFetching, error: singleError, refetch } = useQuery({
    queryKey: ["verify", source, effective],
    queryFn: () => fetchVerify(effective, source),
    enabled: !showAll && !!effective,
    refetchOnWindowFocus: false,
    refetchInterval: 0,
  });

  // Parallel fan-out across all eligible deployments when "all" is picked.
  const allQueries = useQueries({
    queries: eligibleDeployments.map((d) => ({
      queryKey: ["verify", source, d.id],
      queryFn: () => fetchVerify(d.id, source),
      enabled: showAll,
      refetchOnWindowFocus: false,
      refetchInterval: 0,
      staleTime: 60_000,
    })),
  });
  const allRows: AllRow[] = eligibleDeployments.map((d, i) => {
    const q = allQueries[i];
    if (q.isLoading || q.isFetching) return { deployment: d, status: "loading" };
    if (q.error) return { deployment: d, status: "error", error: String((q.error as Error).message) };
    if (q.data) return { deployment: d, status: "ok", data: q.data };
    return { deployment: d, status: "loading" };
  });

  const handleRefresh = () => {
    if (showAll) {
      eligibleDeployments.forEach((d) =>
        qc.invalidateQueries({ queryKey: ["verify", source, d.id] }),
      );
      allQueries.forEach((q) => q.refetch());
    } else {
      qc.invalidateQueries({ queryKey: ["verify", source, effective] });
      refetch();
    }
  };

  const onSourceChange = (s: VerifySource) => {
    setSource(s);
    setSelected("");
  };

  const tone = (n: number) => (n === 0 ? "ok" : Math.abs(n) < 5 ? "warn" : "bad");
  const sourceLabel = source === "grafana" ? "Grafana now" : "Prometheus now";
  const sourceShort = source === "grafana" ? "Grafana" : "Prometheus";

  return (
    <>
      <div className="filters" style={{ alignItems: "center" }}>
        <div className="seg">
          <button
            className={`seg-btn ${source === "grafana" ? "active" : ""}`}
            onClick={() => onSourceChange("grafana")}
          >
            Grafana
          </button>
          <button
            className={`seg-btn ${source === "prometheus" ? "active" : ""}`}
            onClick={() => onSourceChange("prometheus")}
          >
            Prometheus
          </button>
        </div>
        <select
          value={showAll ? ALL : effective}
          onChange={(e) => setSelected(e.target.value)}
        >
          <option value={ALL}>All deployments ({eligibleDeployments.length})</option>
          {(eligibleDeployments as Deployment[]).map((d) => (
            <option key={d.id} value={d.id}>
              {d.name}
            </option>
          ))}
        </select>
        <button
          className="fb-btn"
          disabled={(showAll ? false : !effective) || (showAll ? false : singleFetching)}
          onClick={handleRefresh}
        >
          {showAll ? "Re-check all" : singleFetching ? "Checking…" : "Check now"}
        </button>
        {!showAll && single ? (
          <span className="muted">checked {new Date(single.checked_at).toLocaleTimeString()}</span>
        ) : null}
      </div>

      {showAll ? (
        <AllDeploymentsView rows={allRows} sourceShort={sourceShort} onPick={setSelected} />
      ) : singleError ? (
        <div className="empty">{String((singleError as Error).message)}</div>
      ) : !single ? (
        <div className="empty">
          Pick a {sourceShort}-backed deployment and click <b>Check now</b>.
        </div>
      ) : (
        <>
          <div className="metric-grid">
            <Card label={sourceLabel} value={single.grafana_total} sub="fresh fetch" />
            <Card label="Webapp DB (active)" value={single.db_total} />
            <Card
              label="Delta"
              value={single.delta > 0 ? `+${single.delta}` : single.delta}
              sub={
                single.delta === 0
                  ? "in sync"
                  : single.delta > 0
                  ? "webapp behind"
                  : "webapp ahead (stale rows?)"
              }
              tone={tone(single.delta)}
            />
            <Card
              label="Missing in webapp"
              value={single.missing_in_db.length}
              tone={tone(single.missing_in_db.length)}
            />
            <Card
              label={`Missing in ${sourceShort}`}
              value={single.missing_in_grafana.length}
              sub="likely resolved upstream"
              tone={single.missing_in_grafana.length === 0 ? "ok" : "warn"}
            />
          </div>

          <section className="handover-section">
            <h2>Per-alarm comparison</h2>
            <AlarmTable rows={single.by_alarm} sourceLabel={sourceShort} />
          </section>

          <section className="handover-section">
            <h2>Missing in webapp (in {sourceShort} but not in DB)</h2>
            <Rows rows={single.missing_in_db} />
          </section>

          <section className="handover-section">
            <h2>Missing in {sourceShort} (still active in DB but not firing now)</h2>
            <Rows rows={single.missing_in_grafana} />
          </section>
        </>
      )}
    </>
  );
}
