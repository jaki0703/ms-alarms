from __future__ import annotations

import hashlib
from datetime import datetime, timezone
from typing import Any

from app.models import Alert


def _parse_dt(value: str | None) -> datetime:
    if not value:
        return datetime.now(timezone.utc)
    try:
        return datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError:
        return datetime.now(timezone.utc)


def _external_key(deployment_id: str, source: str, payload: dict[str, Any]) -> str:
    """Stable hash so repeated polls upsert instead of inserting duplicates.

    Grafana provides a native `fingerprint` per alert instance — use it when
    present for perfect 1:1 matching with upstream. For sources that don't
    expose one (e.g. MCP mocks), fall back to composite dedup on
    (deployment, source, alarm_id, entity, fired_at).
    """
    fingerprint = payload.get("fingerprint")
    if fingerprint:
        return hashlib.sha256(
            f"{deployment_id}|{source}|{fingerprint}".encode()
        ).hexdigest()
    entity = payload.get("entity") or {}
    parts = [
        deployment_id,
        source,
        str(payload.get("alarm_id", "")),
        str(entity.get("type", "")),
        str(entity.get("value", "")),
        str(payload.get("fired_at", "")),
    ]
    return hashlib.sha256("|".join(parts).encode()).hexdigest()


def normalize(deployment_id: str, source: str, payload: dict[str, Any]) -> Alert:
    """Convert an MCP tool output row into an Alert row.

    Expected payload shape (from the mock MCP server and Infobip MCP contract):
      {
        "fired_at":    "ISO 8601",
        "alarm_id":    "<str>",
        "severity":    "low | high | critical",
        "entity":      {"type": "...", "value": "..."},
        "metric":      {"name": "...", "value": <num>, "threshold": <num>},
        "context_url": "<str>"
      }
    Missing fields default to sensible values; unknown fields are preserved in `raw`.
    """
    entity = payload.get("entity") or {}
    metric = payload.get("metric") or {}
    return Alert(
        external_key=_external_key(deployment_id, source, payload),
        fired_at=_parse_dt(payload.get("fired_at")),
        deployment_id=deployment_id,
        source=source,
        alarm_id=str(payload.get("alarm_id", "unknown")),
        severity=str(payload.get("severity", "low")),
        entity_type=entity.get("type"),
        entity_value=entity.get("value"),
        metric_name=metric.get("name"),
        metric_value=metric.get("value"),
        metric_threshold=metric.get("threshold"),
        context_url=payload.get("context_url"),
        raw=payload,
        status="active",
    )
