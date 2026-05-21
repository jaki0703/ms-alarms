# MS Unified Alarms Webapp

One webapp that pulls alarms from each deployment's available data sources via MCP, stores them in Postgres, and surfaces them in a React UI. See TUFX-151 and `C:\Users\jvrbanjac\.claude\plans\let-s-make-plan-now-elegant-marshmallow.md` for context.

## Quick start (local Docker with mock MCP)

```bash
cp .env.example .env
# Any non-empty values work with the mock profile:
echo 'SMART_PH_ELK_MCP_TOKEN=mock'  >> .env
echo 'SMART_PH_A2PX_MCP_TOKEN=mock' >> .env
echo 'INDOSAT_A2PX_MCP_TOKEN=mock'  >> .env

docker-compose --profile mock up --build
```

- Web: http://localhost:3000
- API: http://localhost:8000 (Swagger UI at `/docs`)
- DB:  localhost:5432 (`ms` / `ms` / `ms_alarms`)

## Pointing at real Infobip MCP servers

1. Edit `api/app/deployments.yaml` — replace `http://mock-mcp:9000/...` URLs with the real Infobip MCP endpoints.
2. Put real tokens in `.env` (one per `auth_env` entry in the YAML).
3. `docker-compose up --build` (without the `mock` profile).

To add a new deployment, just add a block to `deployments.yaml` — no code change. Capability discovery automatically hides tools the MCP server doesn't expose.

## Demo script (3-day hackathon)

### 1. End-to-end pipeline (Day 1)
1. `docker-compose --profile mock up --build`
2. Wait ~30 s. API logs should show:
   - `[mcp] smart-ph-elk: tools=['get_firing_alerts']`
   - `[mcp] smart-ph-a2px: tools=['get_firing_alerts']`
   - `[mcp] indosat-a2px: tools=['get_firing_alerts']`
   - `[poller] smart-ph/smart-ph-elk: upserted 2 alerts`
3. Open http://localhost:3000 — **Alerts** page shows rows from both deployments and both sources.
4. Filter by source = `a2px` → only A2PX alerts remain.
5. `curl http://localhost:8000/api/alerts | jq` — same rows in normalized schema.

### 2. Feedback + metrics + adoption (Day 2)
1. Edit the **user** field in the header to `alice`. Click 👍 on an alert.
2. Open http://localhost:3000 in a second browser (or Incognito). Set user to `bob`. Click 👎 on a different alert.
3. Open **Metrics** — `Feedback total: 2`, `Usefulness ratio: 50%`, `Weekly active users: 2`.
4. **Handover** → pick region `apac` → per-deployment sections for Smart PH and Indosat showing key active alerts sorted critical→high→low.

### 3. Per-deployment flexibility (Day 3 — capability discovery)
Already visible in the demo above:

- Smart PH has **ELK + A2PX** → alerts from both sources.
- Indosat has **only A2PX** (no ELK — matches Confluence: "not enough resources"). The UI shows only A2PX rows for it. If you add an ELK block to Indosat in `deployments.yaml` pointing at a non-existent server, capability discovery will log a warning and skip it — no code change needed.

### 4. Subscriptions / "My alerts" (Day 3)
1. Go to **My alerts**. Check the box next to `Smart Philippines` — within seconds the page populates with its active alerts.
2. Check `IOH Indonesia` too — more alerts appear.
3. Uncheck Smart PH — it disappears from "My alerts" but remains on the main Alerts page.
4. Switch user to a different name — "My alerts" is empty (subscriptions are per-user).

### 5. Pipeline liveness (Day 3 — resilience)
1. Stop the mock MCP server: `docker-compose stop mock-mcp`
2. Wait ~3 minutes. The poller will log: `[poller] smart-ph: silent for … — emitting synthetic alert`.
3. Refresh **Alerts** — a new row appears for each silent deployment with `source=pipeline` and `alarm_id=deployment_silent`. Severity is `high`.
4. `docker-compose start mock-mcp`. On the next poll the log says `[poller] smart-ph: silence resolved (1 alerts)` and the synthetic row's status flips to `resolved` (no longer shown in the default active filter).

## Repo layout

```
ms-alarms-app/
├── docker-compose.yml
├── .env.example
├── api/                         # FastAPI backend
│   ├── app/
│   │   ├── main.py              # FastAPI + lifespan (starts poller)
│   │   ├── config.py            # Settings + YAML loader
│   │   ├── db.py                # SQLAlchemy engine/session
│   │   ├── models.py            # ORM: Deployment / Alert / Feedback / Subscription / UiEvent
│   │   ├── schemas.py           # Pydantic DTOs
│   │   ├── mcp_client.py        # JSON-RPC MCP client over HTTP + capability discovery
│   │   ├── normalizer.py        # MCP tool output → Alert row
│   │   ├── poller.py            # APScheduler loop + liveness silence detection
│   │   ├── deployments.yaml     # Per-deployment MCP registry (edit to add deployments)
│   │   └── routers/
│   │       ├── alerts.py        # GET /api/alerts, GET /api/deployments
│   │       ├── feedback.py      # POST/GET /api/alerts/{id}/feedback
│   │       ├── metrics.py       # GET /api/metrics
│   │       ├── handover.py      # GET /api/handover/{region}
│   │       ├── events.py        # POST /api/events (adoption tracking)
│   │       └── subscriptions.py # GET/POST/DELETE /api/subscriptions, GET /api/alerts/mine
│   └── alembic/                 # DB migrations
├── web/                         # Vite + React + TypeScript
│   └── src/
│       ├── App.tsx              # Router + nav + user picker
│       ├── api.ts               # fetch wrappers
│       ├── user.tsx             # UserProvider (localStorage-backed X-User)
│       ├── useUiTracking.ts     # page_view tracker for WAU
│       ├── components/          # AlertCard (with 👍/👎), FilterBar
│       └── pages/               # Alerts, MyAlerts, Handover, Metrics
└── mock-mcp/                    # Tiny JSON-RPC MCP stub for the local demo
    └── server.py
```

## Known limits / after hackathon

- **No SSO yet** — user identity is the `X-User` header (editable in the UI header for demo). Add OIDC middleware when wiring the real identity provider; the header contract stays the same.
- Real Infobip MCP endpoints are **not** configured — swap URLs in `deployments.yaml` when they're available.
- Polling interval is 30 s (env: `POLL_INTERVAL_SECONDS`); silence threshold is 3 min (hard-coded in `poller.py`).
- No ILM/retention on Postgres — hackathon demo. Add a nightly cleanup job before any production use.
