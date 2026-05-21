import { useState } from "react";
import { BrowserRouter, NavLink, Navigate, Route, Routes } from "react-router-dom";
import AlertsPage from "./pages/AlertsPage";
import LandingPage from "./pages/LandingPage";
import MetricsPage from "./pages/MetricsPage";
import MyAlertsPage from "./pages/MyAlertsPage";
import VerifyPage from "./pages/VerifyPage";
import ViewModal from "./components/ViewModal";
import { TzProvider, TZ_OPTIONS, useTz } from "./tz";
import { ViewProvider, useView, isAdmin } from "./view";
import { PEOPLE } from "./people";
import { useUiTracking } from "./useUiTracking";

function ViewBadge({ onClick }: { onClick: () => void }) {
  const { view } = useView();
  if (!view) return null;
  return (
    <button className="view-badge" onClick={onClick} title="Switch view">
      <span className="muted">view:</span>
      <span className="view-badge-name">{view.name}</span>
      <span className={`badge ${view.kind === "admin" ? "sev-critical" : "source"}`}>
        {view.kind}
      </span>
    </button>
  );
}

function TzPicker() {
  const { tz, setTz } = useTz();
  return (
    <label className="user-picker">
      <span className="muted">tz:</span>
      <select value={tz} onChange={(e) => setTz(e.target.value)}>
        {TZ_OPTIONS.map((o) => (
          <option key={o.value} value={o.value}>
            {o.label}
          </option>
        ))}
      </select>
    </label>
  );
}

function PageTracker() {
  useUiTracking();
  return null;
}

function Shell() {
  const { view, identity, clearIdentity, setViewName } = useView();
  const [modalOpen, setModalOpen] = useState(false);
  const admin = !!view && isAdmin(view.kind);

  if (!view) {
    return <main><div className="empty">Loading views…</div></main>;
  }

  if (!identity) {
    return <LandingPage />;
  }

  const personDisplay = PEOPLE.find((p) => p.slug === identity)?.name ?? identity;

  return (
    <>
      <PageTracker />
      <header>
        <h1>MS Alarms</h1>
        <nav className="nav">
          {admin ? <NavLink to="/" end>Alerts</NavLink> : null}
          <NavLink to="/mine" end={!admin}>My alerts</NavLink>
          <NavLink to="/metrics">Metrics</NavLink>
          {admin ? <NavLink to="/verify">Verify</NavLink> : null}
        </nav>
        <span className="spacer" />
        <TzPicker />
        <span className="muted" style={{ fontSize: 12 }}>{personDisplay}</span>
        <button
          className="fb-btn"
          style={{ fontSize: 12 }}
          title="Switch identity"
          onClick={() => { clearIdentity(); setViewName("admin"); }}
        >
          Not you?
        </button>
        <ViewBadge onClick={() => setModalOpen(true)} />
      </header>
      <main>
        <Routes>
          {admin ? (
            <Route path="/" element={<AlertsPage />} />
          ) : (
            <Route path="/" element={<Navigate to="/mine" replace />} />
          )}
          <Route path="/mine" element={<MyAlertsPage />} />
          <Route path="/metrics" element={<MetricsPage />} />
          {admin ? <Route path="/verify" element={<VerifyPage />} /> : null}
          <Route path="*" element={<Navigate to={admin ? "/" : "/mine"} replace />} />
        </Routes>
      </main>
      <ViewModal open={modalOpen} onClose={() => setModalOpen(false)} />
    </>
  );
}

export default function App() {
  return (
    <ViewProvider>
      <TzProvider>
        <BrowserRouter>
          <Shell />
        </BrowserRouter>
      </TzProvider>
    </ViewProvider>
  );
}
