import { useState } from "react";
import { useQuery } from "@tanstack/react-query";
import { fetchAlerts, fetchDeployments, type AlertFilters } from "../api";
import AlertTable from "../components/AlertTable";
import FilterBar from "../components/FilterBar";

export default function AlertsPage() {
  const [filters, setFilters] = useState<AlertFilters>({});

  const { data: deployments = [] } = useQuery({
    queryKey: ["deployments"],
    queryFn: fetchDeployments,
    staleTime: 60_000,
  });

  const { data: alerts = [], isLoading, error } = useQuery({
    queryKey: ["alerts", filters],
    queryFn: () => fetchAlerts(filters),
  });

  return (
    <>
      <FilterBar filters={filters} onChange={setFilters} deployments={deployments} />
      {error ? (
        <div className="empty">Failed to load alerts: {String(error)}</div>
      ) : isLoading ? (
        <div className="empty">Loading…</div>
      ) : (
        <AlertTable alerts={alerts} />
      )}
    </>
  );
}
