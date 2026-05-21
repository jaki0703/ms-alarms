from __future__ import annotations

import logging

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.config import load_deployments
from app.db import get_session
from app.grafana_server import parse_alertmanager_alert
from app.normalizer import normalize
from app.poller import _upsert_alerts

log = logging.getLogger(__name__)

router = APIRouter(prefix="/api/webhooks", tags=["webhooks"])


@router.post("/deployments/{deployment_id}/grafana")
def grafana_webhook(
    deployment_id: str,
    payload: dict,
    session: Session = Depends(get_session),
) -> dict:
    """Receive Grafana unified alerting webhook pushes.

    Grafana fires this immediately when an alert transitions to Alerting state,
    eliminating the polling blind-spot for short-lived alerts.
    Only 'firing' alerts are ingested — 'resolved' events are ignored because
    alert resolution is driven by user feedback, not Grafana's state.
    """
    dep = next((d for d in load_deployments() if d.id == deployment_id), None)
    if dep is None:
        raise HTTPException(status_code=404, detail=f"unknown deployment: {deployment_id}")

    grafana_url = next(
        (s.url for s in dep.mcp_servers if s.type == "grafana"),
        "",
    )

    alerts_by_key = {}
    for item in payload.get("alerts") or []:
        if item.get("status") != "firing":
            continue
        parsed = parse_alertmanager_alert(item, grafana_url)
        row_source = parsed.pop("_source", None) or "elk"
        alert = normalize(deployment_id, row_source, parsed)
        if alert.external_key not in alerts_by_key:
            alerts_by_key[alert.external_key] = alert

    n = _upsert_alerts(session, alerts_by_key)
    log.info("[webhook] %s: ingested %s alerts", deployment_id, n)
    return {"ingested": n}
