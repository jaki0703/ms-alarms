import type { AlertFilters, Deployment } from "../api";

type Props = {
  filters: AlertFilters;
  onChange: (next: AlertFilters) => void;
  deployments: Deployment[];
};

export default function FilterBar({ filters, onChange, deployments }: Props) {
  const regions = Array.from(new Set(deployments.map((d) => d.region))).sort();

  return (
    <div className="filters">
      <select
        value={filters.deployment ?? ""}
        onChange={(e) => onChange({ ...filters, deployment: e.target.value || undefined })}
      >
        <option value="">All deployments</option>
        {deployments.map((d) => (
          <option key={d.id} value={d.id}>
            {d.name}
          </option>
        ))}
      </select>
      <select
        value={filters.region ?? ""}
        onChange={(e) => onChange({ ...filters, region: e.target.value || undefined })}
      >
        <option value="">All regions</option>
        {regions.map((r) => (
          <option key={r} value={r}>
            {r}
          </option>
        ))}
      </select>
      <select
        value={filters.source ?? ""}
        onChange={(e) => onChange({ ...filters, source: e.target.value || undefined })}
      >
        <option value="">All sources</option>
        <option value="elk">ELK</option>
        <option value="a2px">A2PX</option>
        <option value="prometheus">Prometheus</option>
      </select>
    </div>
  );
}
