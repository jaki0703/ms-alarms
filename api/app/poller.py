from __future__ import annotations

import asyncio
import hashlib
import logging
from datetime import datetime, timedelta, timezone

from apscheduler.schedulers.asyncio import AsyncIOScheduler
from sqlalchemy import select, update
from sqlalchemy.orm import Session

from app.config import DeploymentConfig, MCPServerConfig, get_settings, load_deployments
from app.db import SessionLocal
from app.mcp_client import MCPError, MCPRegistry, MCPServer
from app.models import Alert, Deployment
from app.normalizer import normalize

log = logging.getLogger(__name__)

SILENCE_THRESHOLD = timedelta(minutes=3)


def _upsert_alerts(session: Session, alerts_by_key: dict[str, Alert]) -> int:
    """Insert new alerts and reactivate/update existing ones by external_key.

    Idempotent — calling twice with the same alerts is safe.
    Returns the number of alerts processed.
    """
    if not alerts_by_key:
        return 0
    fresh_keys = set(alerts_by_key.keys())
    matching = list(session.scalars(select(Alert).where(Alert.external_key.in_(fresh_keys))))
    matching_by_key = {a.external_key: a for a in matching}

    for key, new in alerts_by_key.items():
        row = matching_by_key.get(key)
        if row is None:
            continue
        row.metric_value = new.metric_value
        row.severity = new.severity
        row.status = "active"

    to_insert = [alerts_by_key[k] for k in fresh_keys - matching_by_key.keys()]
    if to_insert:
        session.add_all(to_insert)

    session.commit()
    return len(alerts_by_key)


def _source_from_server(server_cfg: MCPServerConfig) -> str:
    name = server_cfg.name
    if "-" not in name:
        return name
    return name.rsplit("-", 1)[-1]


def _seed_deployments(deployments: list[DeploymentConfig]) -> None:
    with SessionLocal() as session:
        for dep in deployments:
            existing = session.get(Deployment, dep.id)
            if existing is None:
                session.add(
                    Deployment(id=dep.id, name=dep.name, region=dep.region, project=dep.project)
                )
            else:
                existing.name = dep.name
                existing.region = dep.region
                existing.project = dep.project
        session.commit()


async def _poll_server(dep: DeploymentConfig, server: MCPServer) -> tuple[bool, int]:
    default_source = _source_from_server(server.config)
    try:
        rows = await server.call_tool("get_firing_alerts")
    except MCPError as exc:
        log.warning("[poller] %s/%s: call failed: %s", dep.id, server.config.name, exc)
        return False, 0

    # Normalize + dedupe in memory. A Grafana server returns alerts across both
    # ELK and A2PX folders and injects `_source` per-payload; MCP servers leave
    # it unset so the server's default source applies.
    alerts_by_key: dict[str, Alert] = {}
    sources_seen: set[str] = set()
    for payload in rows:
        row_source = payload.pop("_source", None) or default_source
        alert = normalize(dep.id, row_source, payload)
        if alert.external_key in alerts_by_key:
            continue
        alerts_by_key[alert.external_key] = alert
        sources_seen.add(row_source)

    # What sources does this server authoritatively cover? Grafana covers both
    # ELK + A2PX even in a zero-alert response (used to resolve stale rows).
    server_sources = set(getattr(server, "sources_covered", None) or ()) | {default_source}

    with SessionLocal() as session:
        n = _upsert_alerts(session, alerts_by_key)

    return True, n


def _silence_key(deployment_id: str, since_iso: str) -> str:
    return hashlib.sha256(
        f"pipeline|{deployment_id}|deployment_silent|{since_iso}".encode()
    ).hexdigest()


def _emit_silence_alert(deployment_id: str, silent_since: datetime) -> None:
    since_iso = silent_since.isoformat()
    key = _silence_key(deployment_id, since_iso)
    with SessionLocal() as session:
        existing = session.scalar(select(Alert).where(Alert.external_key == key))
        if existing is None:
            session.add(
                Alert(
                    external_key=key,
                    fired_at=silent_since,
                    deployment_id=deployment_id,
                    source="pipeline",
                    alarm_id="deployment_silent",
                    severity="high",
                    entity_type="deployment",
                    entity_value=deployment_id,
                    raw={"reason": "MCP polling silent", "silent_since": since_iso},
                    status="active",
                )
            )
        else:
            existing.status = "active"
        session.commit()


def _resolve_silence_alerts(deployment_id: str) -> int:
    with SessionLocal() as session:
        stmt = (
            update(Alert)
            .where(
                Alert.deployment_id == deployment_id,
                Alert.source == "pipeline",
                Alert.alarm_id == "deployment_silent",
                Alert.status == "active",
            )
            .values(status="resolved")
        )
        result = session.execute(stmt)
        session.commit()
        return result.rowcount or 0


class Poller:
    def __init__(self) -> None:
        self.deployments: list[DeploymentConfig] = load_deployments()
        self.registry = MCPRegistry(self.deployments)
        self.scheduler = AsyncIOScheduler()
        now = datetime.now(timezone.utc)
        self._last_success: dict[str, datetime] = {dep.id: now for dep in self.deployments}

    async def start(self) -> None:
        _seed_deployments(self.deployments)
        self.scheduler.add_job(
            self._tick,
            "interval",
            seconds=get_settings().poll_interval_seconds,
            id="poll-all",
            max_instances=1,
            coalesce=True,
        )
        self.scheduler.start()
        # Run discovery + first tick entirely in the background so the FastAPI
        # startup lifespan completes immediately and /api/views responds at once,
        # even if prometheus-mcp is still warming up.
        asyncio.create_task(self._discover_then_tick())
        log.info(
            "[poller] started, interval=%ss, deployments=%s",
            get_settings().poll_interval_seconds,
            [d.id for d in self.deployments],
        )

    async def _discover_then_tick(self) -> None:
        await self.registry.discover_all()
        await self._tick()

    async def _tick(self) -> None:
        now = datetime.now(timezone.utc)
        for dep in self.deployments:
            servers = self.registry.for_deployment(dep.id)
            if not servers:
                continue
            any_success = False
            for server in servers:
                try:
                    ok, n = await _poll_server(dep, server)
                except Exception:
                    log.exception("[poller] %s/%s: unexpected failure", dep.id, server.config.name)
                    ok, n = False, 0
                if ok:
                    any_success = True
                if n:
                    log.info("[poller] %s/%s: upserted %s alerts", dep.id, server.config.name, n)

            if any_success:
                prev = self._last_success.get(dep.id)
                self._last_success[dep.id] = now
                if prev is not None and (now - prev) > SILENCE_THRESHOLD:
                    resolved = _resolve_silence_alerts(dep.id)
                    if resolved:
                        log.info("[poller] %s: silence resolved (%s alerts)", dep.id, resolved)
            else:
                last_ok = self._last_success.get(dep.id, now)
                if (now - last_ok) > SILENCE_THRESHOLD:
                    log.warning(
                        "[poller] %s: silent for %s (threshold %s) — emitting synthetic alert",
                        dep.id,
                        now - last_ok,
                        SILENCE_THRESHOLD,
                    )
                    _emit_silence_alert(dep.id, last_ok)

    async def stop(self) -> None:
        self.scheduler.shutdown(wait=False)
        await self.registry.aclose()
