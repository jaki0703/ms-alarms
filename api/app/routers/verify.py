from __future__ import annotations

import itertools
import json
from collections import Counter
from datetime import datetime, timezone

import httpx
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.config import load_deployments
from app.db import get_session
from app.grafana_server import GrafanaServer
from app.mcp_client import MCPError
from app.models import Alert

router = APIRouter(prefix="/api", tags=["verify"])


class ByAlarm(BaseModel):
    alarm_id: str
    grafana_count: int
    db_count: int
    delta: int  # grafana - db; positive means DB is missing some


class VerifyRow(BaseModel):
    alarm_id: str
    entity: str | None
    fired_at: str | None
    context_url: str | None


class VerifyOut(BaseModel):
    deployment: str
    checked_at: str
    grafana_total: int
    db_total: int
    delta: int  # grafana_total - db_total
    missing_in_db: list[VerifyRow]       # fresh Grafana alerts not in our DB
    missing_in_grafana: list[VerifyRow]  # DB active rows no longer firing in Grafana
    by_alarm: list[ByAlarm]


def _norm_ts(value: str | datetime | None) -> str | None:
    if value is None:
        return None
    if isinstance(value, datetime):
        dt = value
    else:
        try:
            dt = datetime.fromisoformat(str(value).replace("Z", "+00:00"))
        except ValueError:
            return str(value)
    dt = dt.astimezone(timezone.utc).replace(microsecond=0)
    return dt.strftime("%Y-%m-%dT%H:%M:%SZ")


@router.get("/verify/{deployment_id}", response_model=VerifyOut)
async def verify(deployment_id: str, session: Session = Depends(get_session)) -> VerifyOut:
    dep = next((d for d in load_deployments() if d.id == deployment_id), None)
    if dep is None:
        raise HTTPException(status_code=404, detail="unknown deployment")

    grafana_cfg = next((s for s in dep.mcp_servers if s.type == "grafana"), None)
    if grafana_cfg is None:
        raise HTTPException(
            status_code=400,
            detail="deployment has no Grafana source — /verify only supports grafana-backed deployments",
        )

    server = GrafanaServer(grafana_cfg)
    try:
        await server.discover()
        try:
            grafana_rows = await server.call_tool("get_firing_alerts")
        except MCPError as exc:
            raise HTTPException(status_code=502, detail=f"Grafana fetch failed: {exc}") from exc
    finally:
        await server.aclose()

    def gf_key(row: dict) -> tuple:
        # Prefer Grafana's fingerprint — it's the upstream unique ID.
        fp = row.get("fingerprint")
        if fp:
            return ("fp", fp)
        entity = row.get("entity") or {}
        return (row.get("alarm_id"), entity.get("value"), _norm_ts(row.get("fired_at")))

    gf_by_key: dict[tuple, dict] = {}
    for r in grafana_rows:
        k = gf_key(r)
        gf_by_key.setdefault(k, r)

    db_rows = list(
        session.scalars(
            select(Alert).where(
                Alert.deployment_id == deployment_id,
                Alert.status == "active",
                Alert.source.in_(["elk", "a2px"]),
            )
        )
    )
    db_by_key: dict[tuple, Alert] = {}
    for a in db_rows:
        fp = (a.raw or {}).get("fingerprint") if isinstance(a.raw, dict) else None
        if fp:
            k = ("fp", fp)
        else:
            k = (a.alarm_id, a.entity_value, _norm_ts(a.fired_at))
        db_by_key.setdefault(k, a)

    missing_in_db_keys = sorted(
        [k for k in gf_by_key if k not in db_by_key],
        key=lambda k: gf_by_key[k].get("fired_at") or "",
        reverse=True,
    )
    missing_in_gf_keys = sorted(
        [k for k in db_by_key if k not in gf_by_key],
        key=lambda k: _norm_ts(db_by_key[k].fired_at) or "",
        reverse=True,
    )

    missing_in_db = [
        VerifyRow(
            alarm_id=gf_by_key[k].get("alarm_id", "") or "",
            entity=(gf_by_key[k].get("entity") or {}).get("value"),
            fired_at=_norm_ts(gf_by_key[k].get("fired_at")),
            context_url=gf_by_key[k].get("context_url"),
        )
        for k in missing_in_db_keys[:50]
    ]
    missing_in_grafana = [
        VerifyRow(
            alarm_id=db_by_key[k].alarm_id,
            entity=db_by_key[k].entity_value,
            fired_at=_norm_ts(db_by_key[k].fired_at),
            context_url=db_by_key[k].context_url,
        )
        for k in missing_in_gf_keys[:50]
    ]

    gf_counts = Counter(r.get("alarm_id") for r in grafana_rows)
    db_counts = Counter(a.alarm_id for a in db_rows)
    all_alarms = set(gf_counts) | set(db_counts)
    by_alarm = sorted(
        (
            ByAlarm(
                alarm_id=a or "",
                grafana_count=gf_counts.get(a, 0),
                db_count=db_counts.get(a, 0),
                delta=gf_counts.get(a, 0) - db_counts.get(a, 0),
            )
            for a in all_alarms
        ),
        key=lambda b: (-abs(b.delta), -b.grafana_count, b.alarm_id),
    )

    return VerifyOut(
        deployment=deployment_id,
        checked_at=datetime.now(timezone.utc).isoformat(),
        grafana_total=len(grafana_rows),
        db_total=len(db_rows),
        delta=len(grafana_rows) - len(db_rows),
        missing_in_db=missing_in_db,
        missing_in_grafana=missing_in_grafana,
        by_alarm=by_alarm,
    )


# ---------------------------------------------------------------------------
# Prometheus verify
# ---------------------------------------------------------------------------

import os

PROMETHEUS_MCP_URL = os.environ.get("PROMETHEUS_MCP_URL", "http://localhost:9100")
_rpc_id = itertools.count(1)


async def _fetch_prometheus_alerts(deployment_id: str) -> list[dict]:
    """Hit the local Prometheus MCP via JSON-RPC tools/call. Returns the same
    payload list the poller would see."""
    request = {
        "jsonrpc": "2.0",
        "id": next(_rpc_id),
        "method": "tools/call",
        "params": {"name": "get_firing_alerts", "arguments": {}},
    }
    url = f"{PROMETHEUS_MCP_URL.rstrip('/')}/mcp/{deployment_id}"
    async with httpx.AsyncClient(timeout=30.0) as client:
        try:
            resp = await client.post(url, json=request)
            resp.raise_for_status()
        except httpx.HTTPError as exc:
            raise HTTPException(status_code=502, detail=f"Prometheus MCP fetch failed: {exc}") from exc
    body = resp.json()
    if "error" in body:
        raise HTTPException(status_code=502, detail=f"Prometheus MCP error: {body['error']}")
    content = body.get("result", {}).get("content", []) or []
    if not content:
        return []
    try:
        return json.loads(content[0].get("text", "[]"))
    except (KeyError, json.JSONDecodeError) as exc:
        raise HTTPException(status_code=502, detail=f"Prometheus MCP returned non-JSON: {exc}") from exc


@router.get("/verify/prometheus/{deployment_id}", response_model=VerifyOut)
async def verify_prometheus(
    deployment_id: str,
    session: Session = Depends(get_session),
) -> VerifyOut:
    dep = next((d for d in load_deployments() if d.id == deployment_id), None)
    if dep is None:
        raise HTTPException(status_code=404, detail="unknown deployment")
    if not any("prometheus" in s.name for s in dep.mcp_servers):
        raise HTTPException(
            status_code=400,
            detail="deployment has no Prometheus source",
        )

    fresh = await _fetch_prometheus_alerts(deployment_id)

    def fresh_key(row: dict) -> tuple:
        fp = row.get("fingerprint")
        if fp:
            return ("fp", fp)
        entity = row.get("entity") or {}
        return (row.get("alarm_id"), entity.get("value"), _norm_ts(row.get("fired_at")))

    fresh_by_key: dict[tuple, dict] = {}
    for r in fresh:
        fresh_by_key.setdefault(fresh_key(r), r)

    db_rows = list(
        session.scalars(
            select(Alert).where(
                Alert.deployment_id == deployment_id,
                Alert.status == "active",
                Alert.source == "prometheus",
            )
        )
    )
    db_by_key: dict[tuple, Alert] = {}
    for a in db_rows:
        fp = (a.raw or {}).get("fingerprint") if isinstance(a.raw, dict) else None
        if fp:
            k = ("fp", fp)
        else:
            k = (a.alarm_id, a.entity_value, _norm_ts(a.fired_at))
        db_by_key.setdefault(k, a)

    missing_in_db_keys = sorted(
        [k for k in fresh_by_key if k not in db_by_key],
        key=lambda k: fresh_by_key[k].get("fired_at") or "",
        reverse=True,
    )
    missing_in_src_keys = sorted(
        [k for k in db_by_key if k not in fresh_by_key],
        key=lambda k: _norm_ts(db_by_key[k].fired_at) or "",
        reverse=True,
    )

    missing_in_db = [
        VerifyRow(
            alarm_id=fresh_by_key[k].get("alarm_id", "") or "",
            entity=(fresh_by_key[k].get("entity") or {}).get("value"),
            fired_at=_norm_ts(fresh_by_key[k].get("fired_at")),
            context_url=fresh_by_key[k].get("context_url"),
        )
        for k in missing_in_db_keys[:50]
    ]
    missing_in_grafana = [
        VerifyRow(
            alarm_id=db_by_key[k].alarm_id,
            entity=db_by_key[k].entity_value,
            fired_at=_norm_ts(db_by_key[k].fired_at),
            context_url=db_by_key[k].context_url,
        )
        for k in missing_in_src_keys[:50]
    ]

    fresh_counts = Counter(r.get("alarm_id") for r in fresh)
    db_counts = Counter(a.alarm_id for a in db_rows)
    all_alarms = set(fresh_counts) | set(db_counts)
    by_alarm = sorted(
        (
            ByAlarm(
                alarm_id=a or "",
                grafana_count=fresh_counts.get(a, 0),  # field name kept for shape compat
                db_count=db_counts.get(a, 0),
                delta=fresh_counts.get(a, 0) - db_counts.get(a, 0),
            )
            for a in all_alarms
        ),
        key=lambda b: (-abs(b.delta), -b.grafana_count, b.alarm_id),
    )

    return VerifyOut(
        deployment=deployment_id,
        checked_at=datetime.now(timezone.utc).isoformat(),
        grafana_total=len(fresh),
        db_total=len(db_rows),
        delta=len(fresh) - len(db_rows),
        missing_in_db=missing_in_db,
        missing_in_grafana=missing_in_grafana,
        by_alarm=by_alarm,
    )
