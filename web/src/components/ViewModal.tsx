import { useEffect, useMemo, useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import {
  createView,
  deleteView,
  fetchDeployments,
  updateView,
  type Deployment,
  type View,
} from "../api";
import { useView } from "../view";

type Mode = { kind: "list" } | { kind: "create" } | { kind: "edit"; view: View };

type Props = {
  open: boolean;
  onClose: () => void;
};

export default function ViewModal({ open, onClose }: Props) {
  const { view, views, setViewName, refresh } = useView();
  const qc = useQueryClient();
  const [mode, setMode] = useState<Mode>({ kind: "list" });

  const { data: deployments = [] } = useQuery({
    queryKey: ["deployments"],
    queryFn: fetchDeployments,
    staleTime: 60_000,
  });

  // Reset to list view every time the modal is reopened.
  useEffect(() => {
    if (open) setMode({ kind: "list" });
  }, [open]);

  const deleteMut = useMutation({
    mutationFn: (n: string) => deleteView(n),
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: ["views"] });
      refresh();
    },
  });

  if (!open) return null;

  return (
    <div className="modal-backdrop" onClick={onClose}>
      <div className="modal" onClick={(e) => e.stopPropagation()}>
        <div className="modal-header">
          <h2>
            {mode.kind === "list"
              ? "Pick a view"
              : mode.kind === "create"
              ? "New view"
              : `Edit "${mode.view.name}"`}
          </h2>
          <button className="fb-btn" onClick={onClose}>×</button>
        </div>

        {mode.kind === "list" ? (
          <>
            <div className="view-list">
              {views.map((v) => (
                <div
                  key={v.name}
                  className={`view-row ${view?.name === v.name ? "active" : ""}`}
                >
                  <div
                    className="view-row-main"
                    onClick={() => {
                      setViewName(v.name);
                      onClose();
                    }}
                  >
                    <div className="view-name">
                      {v.name}
                      <span
                        className={`badge ${v.kind === "admin" ? "sev-critical" : "source"}`}
                        style={{ marginLeft: 8 }}
                      >
                        {v.kind}
                      </span>
                    </div>
                    <div className="muted" style={{ fontSize: 12, marginTop: 2 }}>
                      {v.kind === "admin"
                        ? "all deployments"
                        : v.deployments.length === 0
                        ? "no deployments selected"
                        : `${v.deployments.length} deployment${v.deployments.length === 1 ? "" : "s"}`}
                    </div>
                  </div>
                  {v.kind !== "admin" ? (
                    <>
                      <button
                        className="fb-btn"
                        title="Edit deployments"
                        onClick={(e) => {
                          e.stopPropagation();
                          setMode({ kind: "edit", view: v });
                        }}
                      >
                        ✎
                      </button>
                      <button
                        className="fb-btn"
                        title="Delete view"
                        onClick={(e) => {
                          e.stopPropagation();
                          if (confirm(`Delete view "${v.name}"?`)) deleteMut.mutate(v.name);
                        }}
                      >
                        🗑
                      </button>
                    </>
                  ) : null}
                </div>
              ))}
            </div>
            <button className="fb-btn primary" onClick={() => setMode({ kind: "create" })}>
              + New view
            </button>
          </>
        ) : (
          <ViewForm
            mode={mode}
            deployments={deployments}
            onCancel={() => setMode({ kind: "list" })}
            onSaved={(saved) => {
              qc.invalidateQueries({ queryKey: ["views"] });
              refresh();
              setViewName(saved.name);
              onClose();
            }}
          />
        )}
      </div>
    </div>
  );
}

function ViewForm({
  mode,
  deployments,
  onCancel,
  onSaved,
}: {
  mode: { kind: "create" } | { kind: "edit"; view: View };
  deployments: Deployment[];
  onCancel: () => void;
  onSaved: (v: View) => void;
}) {
  const editing = mode.kind === "edit";
  const [name, setName] = useState(editing ? mode.view.name : "");
  const [picked, setPicked] = useState<Set<string>>(
    () => new Set(editing ? mode.view.deployments : []),
  );
  const [search, setSearch] = useState("");
  const [error, setError] = useState<string | null>(null);

  const matches = useMemo(() => {
    const q = search.trim().toLowerCase();
    return deployments.filter(
      (d) =>
        !q ||
        d.id.toLowerCase().includes(q) ||
        d.name.toLowerCase().includes(q) ||
        d.region.toLowerCase().includes(q) ||
        d.project.toLowerCase().includes(q),
    );
  }, [deployments, search]);

  const saveMut = useMutation({
    mutationFn: () =>
      editing
        ? updateView(mode.view.name, [...picked])
        : createView(name.trim(), [...picked]),
    onSuccess: (saved) => onSaved(saved),
    onError: (e) => setError(String((e as Error).message)),
  });

  return (
    <div className="view-create">
      <label className="form-row">
        <span>Name</span>
        <input
          value={name}
          onChange={(e) => setName(e.target.value)}
          placeholder="e.g. emea-on-call"
          disabled={editing}
          autoFocus={!editing}
        />
      </label>
      <div className="form-row">
        <span>
          Watched deployments ({picked.size} of {deployments.length})
        </span>
        <div className="dep-search-row">
          <input
            type="text"
            placeholder="Search by name, id, region, or project…"
            value={search}
            onChange={(e) => setSearch(e.target.value)}
          />
          <div className="dep-search-actions">
            <span className="muted">
              {matches.length} match{matches.length === 1 ? "" : "es"}
            </span>
            <button
              type="button"
              className="fb-btn"
              disabled={matches.length === 0}
              onClick={() => {
                const next = new Set(picked);
                matches.forEach((d) => next.add(d.id));
                setPicked(next);
              }}
            >
              Select all matches
            </button>
            <button
              type="button"
              className="fb-btn"
              disabled={picked.size === 0}
              onClick={() => setPicked(new Set())}
            >
              Clear
            </button>
          </div>
        </div>
        <div className="dep-grid">
          {matches.map((d) => {
            const on = picked.has(d.id);
            return (
              <label key={d.id} className="dep-pick">
                <input
                  type="checkbox"
                  checked={on}
                  onChange={() => {
                    const next = new Set(picked);
                    if (on) next.delete(d.id);
                    else next.add(d.id);
                    setPicked(next);
                  }}
                />
                <span>{d.name}</span>
                <span className="muted">
                  {" "}
                  · {d.region} · {d.project}
                </span>
              </label>
            );
          })}
        </div>
      </div>
      {error ? (
        <div className="empty" style={{ color: "var(--sev-high)", padding: 8 }}>
          {error}
        </div>
      ) : null}
      <div className="modal-footer">
        <button className="fb-btn" onClick={onCancel}>
          Cancel
        </button>
        <button
          className="fb-btn primary"
          disabled={(!editing && !name.trim()) || saveMut.isPending}
          onClick={() => saveMut.mutate()}
        >
          {saveMut.isPending ? (editing ? "Saving…" : "Creating…") : editing ? "Save" : "Create"}
        </button>
      </div>
    </div>
  );
}
