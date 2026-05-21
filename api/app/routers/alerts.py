from __future__ import annotations

from fastapi import APIRouter, Depends, Query
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.config import load_deployments
from app.db import get_session
from app.models import Alert, Deployment
from app.schemas import AlertOut, DeploymentOut

router = APIRouter(prefix="/api", tags=["alerts"])


def _verifiable_sources_by_id() -> dict[str, list[str]]:
    """Inspect deployments.yaml to figure out which sources each deployment
    has wired up. Used to drive the Verify page's eligibility filter."""
    out: dict[str, list[str]] = {}
    for dep in load_deployments():
        sources: set[str] = set()
        for s in dep.mcp_servers:
            if (s.type or "mcp") == "grafana":
                sources.add("grafana")
            elif "prometheus" in s.name.lower():
                sources.add("prometheus")
        out[dep.id] = sorted(sources)
    return out


@router.get("/deployments", response_model=list[DeploymentOut])
def list_deployments(session: Session = Depends(get_session)) -> list[DeploymentOut]:
    sources = _verifiable_sources_by_id()
    rows = list(session.scalars(select(Deployment).order_by(Deployment.id)))
    return [
        DeploymentOut(
            id=r.id,
            name=r.name,
            region=r.region,
            project=r.project,
            verifiable_sources=sources.get(r.id, []),
        )
        for r in rows
    ]


@router.get("/alerts", response_model=list[AlertOut])
def list_alerts(
    session: Session = Depends(get_session),
    deployment: str | None = Query(None),
    region: str | None = Query(None),
    source: str | None = Query(None),
    alarm_id: str | None = Query(None),
    status: str | None = Query("active"),
    limit: int = Query(100, ge=1, le=500),
) -> list[Alert]:
    stmt = select(Alert).order_by(Alert.fired_at.desc()).limit(limit)
    if deployment:
        stmt = stmt.where(Alert.deployment_id == deployment)
    if source:
        stmt = stmt.where(Alert.source == source)
    if alarm_id:
        stmt = stmt.where(Alert.alarm_id == alarm_id)
    if status:
        stmt = stmt.where(Alert.status == status)
    if region:
        stmt = stmt.join(Deployment, Alert.deployment_id == Deployment.id).where(
            Deployment.region == region
        )
    return list(session.scalars(stmt))
