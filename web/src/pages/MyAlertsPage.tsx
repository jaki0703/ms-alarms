import { useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import {
  fetchDeployments,
  fetchMyAlerts,
  fetchMyFeedback,
  resetMyFeedback,
  type MyAlerts,
} from "../api";
import AlertTable from "../components/AlertTable";
import ScopeBar from "../components/ScopeBar";
import { useView } from "../view";

const EMPTY: MyAlerts = {
  counts: { needs_review: 0, snoozed: 0, graded: 0 },
  needs_review: [],
  snoozed: [],
  graded: [],
};

export default function MyAlertsPage() {
  const { view } = useView();
  const viewName = view?.name ?? "admin";
  const [showGraded, setShowGraded] = useState(false);
  const [showSnoozed, setShowSnoozed] = useState(false);
  const qc = useQueryClient();

  const { data = EMPTY, isLoading } = useQuery({
    queryKey: ["my-alerts", viewName],
    queryFn: () => fetchMyAlerts(viewName),
  });

  // Kept warm so AlertRow's feedback-state lookup is instant after grade clicks.
  useQuery({
    queryKey: ["feedback-me", viewName],
    queryFn: () => fetchMyFeedback(viewName),
    staleTime: 30_000,
  });

  const { data: deployments = [] } = useQuery({
    queryKey: ["deployments"],
    queryFn: fetchDeployments,
    staleTime: 60_000,
  });

  const resetMut = useMutation({
    mutationFn: () => resetMyFeedback(viewName),
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: ["feedback-me", viewName] });
      qc.invalidateQueries({ queryKey: ["snoozed", viewName] });
      qc.invalidateQueries({ queryKey: ["my-alerts", viewName] });
      qc.invalidateQueries({ queryKey: ["metrics", viewName] });
    },
  });

  if (!view) return null;

  const totalActive = data.counts.needs_review + data.counts.snoozed + data.counts.graded;
  const snoozedShown = data.snoozed.length;
  const gradedShown = data.graded.length;
  const needsShown = data.needs_review.length;

  return (
    <>
      <ScopeBar view={view} deployments={deployments} alertCount={totalActive}>
        <button
          className="fb-btn"
          disabled={resetMut.isPending || data.counts.graded === 0}
          title="Wipe all 👍 / 👎 votes for this view"
          onClick={() => {
            if (confirm("Reset all your grades for this view? This cannot be undone.")) {
              resetMut.mutate();
            }
          }}
        >
          {resetMut.isPending ? "Resetting…" : "Reset my grades"}
        </button>
      </ScopeBar>

      {isLoading ? (
        <div className="empty">Loading…</div>
      ) : totalActive === 0 ? (
        <div className="empty">
          {view.kind !== "admin" && view.deployments.length === 0
            ? "Pick deployments via the view badge to populate this page."
            : "No active alerts in scope."}
        </div>
      ) : (
        <>
          <div className="section-header tone-warn">
            <span className="section-icon">🔔</span>
            <h2>Needs your review</h2>
            <span className="section-count">{data.counts.needs_review}</span>
            <span className="spacer" />
            <span className="muted" style={{ fontSize: 12 }}>
              {needsShown < data.counts.needs_review
                ? `showing ${needsShown} of ${data.counts.needs_review} · newest first`
                : "click 👍 / 👎 to resolve — spam alerts auto-snooze after 10 👎"}
            </span>
          </div>
          {data.counts.needs_review === 0 ? (
            <div className="empty">All caught up — nothing to review ✓</div>
          ) : (
            <AlertTable alerts={data.needs_review} />
          )}

          <div className="section-header tone-snoozed">
            <span className="section-icon">😴</span>
            <h2>Snoozed</h2>
            <span className="section-count">{data.counts.snoozed}</span>
            <span className="spacer" />
            <span className="muted" style={{ fontSize: 12 }}>
              {data.counts.snoozed > snoozedShown
                ? `showing ${snoozedShown} of ${data.counts.snoozed} · auto-hidden pairs (≥10 👎, 0 👍 for this view)`
                : "auto-hidden pairs (≥10 👎, 0 👍 for this view) — un-snooze by 👍-ing one"}
            </span>
            <button
              className="fb-btn"
              onClick={() => setShowSnoozed((v) => !v)}
              disabled={data.counts.snoozed === 0}
            >
              {showSnoozed ? "Hide" : "Show"}
            </button>
          </div>
          {data.counts.snoozed === 0 ? (
            <div className="empty">No snoozed pairs for this view yet.</div>
          ) : showSnoozed ? (
            <AlertTable alerts={data.snoozed} />
          ) : null}

          <div className="section-header tone-ok">
            <span className="section-icon">✓</span>
            <h2>Already graded</h2>
            <span className="section-count">{data.counts.graded}</span>
            <span className="spacer" />
            {data.counts.graded > gradedShown ? (
              <span className="muted" style={{ fontSize: 12 }}>
                showing {gradedShown} of {data.counts.graded}
              </span>
            ) : null}
            <button
              className="fb-btn"
              onClick={() => setShowGraded((v) => !v)}
              disabled={data.counts.graded === 0}
            >
              {showGraded ? "Hide" : "Show"}
            </button>
          </div>
          {data.counts.graded === 0 ? (
            <div className="empty">No graded alerts yet.</div>
          ) : showGraded ? (
            <AlertTable alerts={data.graded} />
          ) : null}
        </>
      )}
    </>
  );
}
