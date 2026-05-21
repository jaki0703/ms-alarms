import {
  Bar,
  BarChart,
  Cell,
  Legend,
  Pie,
  PieChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import type { Verify } from "../api";

type Row = {
  deployment: { id: string; name: string };
  status: "loading" | "ok" | "error";
  data?: Verify;
};

const COLORS = {
  ok: "#3a7a4a",
  warn: "#c8a64b",
  bad: "#f25c5c",
  accent: "#4f9cf9",
  bg: "#1a2029",
  border: "#2a3340",
  muted: "#8a94a0",
  text: "#e4e7eb",
};

const TOOLTIP_STYLE = {
  background: COLORS.bg,
  border: `1px solid ${COLORS.border}`,
  color: COLORS.text,
  fontSize: 12,
};

export function SyncPie({ rows }: { rows: Row[] }) {
  const counts = rows.reduce(
    (acc, r) => {
      if (r.status === "error") acc.errors += 1;
      else if (r.status === "loading") acc.loading += 1;
      else if (r.data) {
        const synced =
          r.data.delta === 0 &&
          r.data.missing_in_db.length === 0 &&
          r.data.missing_in_grafana.length === 0;
        if (synced) acc.inSync += 1;
        else acc.outOfSync += 1;
      }
      return acc;
    },
    { inSync: 0, outOfSync: 0, errors: 0, loading: 0 },
  );

  const data = [
    { name: "In sync", value: counts.inSync, color: COLORS.ok },
    { name: "Out of sync", value: counts.outOfSync, color: COLORS.bad },
    { name: "Errors", value: counts.errors, color: COLORS.warn },
    { name: "Loading", value: counts.loading, color: COLORS.muted },
  ].filter((d) => d.value > 0);

  if (data.length === 0) return null;

  return (
    <div className="chart-card">
      <h3>Sync status</h3>
      <ResponsiveContainer width="100%" height={220}>
        <PieChart>
          <Pie
            data={data}
            dataKey="value"
            nameKey="name"
            innerRadius={50}
            outerRadius={80}
            paddingAngle={2}
            stroke={COLORS.border}
          >
            {data.map((entry, i) => (
              <Cell key={i} fill={entry.color} />
            ))}
          </Pie>
          <Tooltip contentStyle={TOOLTIP_STYLE} />
          <Legend wrapperStyle={{ fontSize: 12, color: COLORS.text }} />
        </PieChart>
      </ResponsiveContainer>
    </div>
  );
}

export function TopDeltaBars({ rows }: { rows: Row[] }) {
  const ranked = rows
    .filter((r) => r.data)
    .map((r) => ({
      name: r.deployment.name,
      delta: r.data!.delta,
      abs: Math.abs(r.data!.delta),
    }))
    .filter((r) => r.delta !== 0)
    .sort((a, b) => b.abs - a.abs)
    .slice(0, 10);

  return (
    <div className="chart-card">
      <h3>Top out-of-sync deployments (by Δ)</h3>
      {ranked.length === 0 ? (
        <div className="empty">All deployments in sync 🎉</div>
      ) : (
        <ResponsiveContainer width="100%" height={Math.max(180, ranked.length * 28 + 40)}>
          <BarChart data={ranked} layout="vertical" margin={{ left: 4, right: 16, top: 4, bottom: 4 }}>
            <XAxis type="number" stroke={COLORS.muted} fontSize={11} />
            <YAxis
              type="category"
              dataKey="name"
              stroke={COLORS.muted}
              width={140}
              fontSize={11}
            />
            <Tooltip contentStyle={TOOLTIP_STYLE} />
            <Bar dataKey="delta">
              {ranked.map((r, i) => (
                <Cell key={i} fill={r.delta > 0 ? COLORS.warn : COLORS.bad} />
              ))}
            </Bar>
          </BarChart>
        </ResponsiveContainer>
      )}
    </div>
  );
}

export function AlertsPerDeploymentBars({ rows, sourceShort }: { rows: Row[]; sourceShort: string }) {
  const ranked = rows
    .filter((r) => r.data && r.data.grafana_total > 0)
    .map((r) => ({
      name: r.deployment.name,
      total: r.data!.grafana_total,
    }))
    .sort((a, b) => b.total - a.total)
    .slice(0, 10);

  if (ranked.length === 0) return null;

  return (
    <div className="chart-card">
      <h3>Top deployments by alerts ({sourceShort})</h3>
      <ResponsiveContainer width="100%" height={Math.max(180, ranked.length * 28 + 40)}>
        <BarChart data={ranked} layout="vertical" margin={{ left: 4, right: 16, top: 4, bottom: 4 }}>
          <XAxis type="number" stroke={COLORS.muted} fontSize={11} />
          <YAxis
            type="category"
            dataKey="name"
            stroke={COLORS.muted}
            width={140}
            fontSize={11}
          />
          <Tooltip contentStyle={TOOLTIP_STYLE} />
          <Bar dataKey="total" fill={COLORS.accent} />
        </BarChart>
      </ResponsiveContainer>
    </div>
  );
}
