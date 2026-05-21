"""Prometheus → MCP bridge for the MS team's 17 Opsgenie-tracked alarms.

Exposes a JSON-RPC MCP endpoint at:

    POST /mcp/{deployment}

with two methods:
  - tools/list  → advertises a single tool `get_firing_alerts`
  - tools/call  → runs every enabled PromQL from `alarms.yaml`, scoped to the
                   deployment's `location_re`, and returns alert payloads in the
                   same shape that the unified alarms webapp already consumes.

Configuration:
  - PROM_URL                 base Prometheus URL (default: https://ndi-prometheus.ib-inet.com)
  - ALARMS_FILE              path to alarms.yaml (default: ./alarms.yaml)
  - DEPLOYMENT_LOCATIONS_FILE  optional JSON map: { deployment_id: location_regex }
                                 e.g. { "smart-ph": "(ph-smart-mkt|ph-smart-ceb)" }
                                 If absent, falls back to inferring from the path.
"""
from __future__ import annotations

import asyncio
import hashlib
import json
import logging
import os
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any
from urllib.parse import quote

import httpx
import yaml
from fastapi import FastAPI, Request

log = logging.getLogger("prometheus-mcp")
logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")

PROM_URL = os.environ.get("PROM_URL", "https://ndi-prometheus.ib-inet.com").rstrip("/")
ALARMS_FILE = Path(os.environ.get("ALARMS_FILE", "alarms.yaml"))
LOCATIONS_FILE = os.environ.get("DEPLOYMENT_LOCATIONS_FILE", "deployments.json")

# Fallback when no per-deployment override file is provided. Add more rows here
# as you onboard deployments. The value is a regex matched against the
# Prometheus `location` label.
DEFAULT_LOCATION_RE: dict[str, str] = {
    "smart-ph": "(ph-smart-mkt|ph-smart-ceb)",
    "indosat":  "(id-indosat|indosat-id)",
    "ethio":    "(et-ethio|ethio)",
    "korek":    "(iq-korek|korek-iq)",
}


def _load_alarms() -> list[dict]:
    if not ALARMS_FILE.exists():
        log.error("alarms file %s not found", ALARMS_FILE)
        return []
    data = yaml.safe_load(ALARMS_FILE.read_text()) or {}
    return [a for a in data.get("alarms", []) if a.get("enabled", True)]


def _load_locations() -> dict[str, str]:
    table = dict(DEFAULT_LOCATION_RE)
    if LOCATIONS_FILE and Path(LOCATIONS_FILE).exists():
        table.update(json.loads(Path(LOCATIONS_FILE).read_text()))
    return table


ALARMS: list[dict] = _load_alarms()
LOCATIONS: dict[str, str] = _load_locations()
log.info("loaded %d enabled alarms, %d deployment mappings", len(ALARMS), len(LOCATIONS))

app = FastAPI(title="Prometheus MCP for MS alarms")
_client = httpx.AsyncClient(timeout=20.0)


@app.on_event("shutdown")
async def _close() -> None:
    await _client.aclose()


def _ok(req_id: Any, result: dict) -> dict:
    return {"jsonrpc": "2.0", "id": req_id, "result": result}


def _err(req_id: Any, code: int, message: str) -> dict:
    return {"jsonrpc": "2.0", "id": req_id, "error": {"code": code, "message": message}}


def _tools_list() -> dict:
    return {
        "tools": [
            {
                "name": "get_firing_alerts",
                "description": (
                    "Run every enabled MS alarm against Prometheus for the requested "
                    "deployment and return a list of currently-firing alert payloads."
                ),
                "inputSchema": {"type": "object", "properties": {}},
            }
        ]
    }


def _fingerprint(deployment: str, alarm_id: str, labels: dict) -> str:
    """Stable per-(alarm, label-set) ID. Lets the webapp dedup across polls
    without storing the alarm twice for the same series."""
    parts = [deployment, alarm_id]
    for k in sorted(labels):
        parts.append(f"{k}={labels[k]}")
    return hashlib.sha256("|".join(parts).encode()).hexdigest()[:16]


def _entity_from_labels(labels: dict) -> tuple[str, str]:
    """Pick the most informative label as the alert's entity."""
    for key in ("system_id", "sender", "esme_id", "gt", "instance"):
        if labels.get(key):
            return key, labels[key]
    if labels.get("location"):
        return "location", labels["location"]
    return "deployment", labels.get("__deployment__", "")


def _graph_url(promql: str) -> str:
    return f"{PROM_URL}/graph?g0.expr={quote(promql, safe='')}&g0.tab=0"


async def _run_one(deployment: str, location_re: str, alarm: dict) -> list[dict]:
    """Run one alarm's PromQL and convert each result row to a webapp payload."""
    raw_promql = alarm["promql"].strip()
    promql = raw_promql.replace("{{location_re}}", location_re)
    url = f"{PROM_URL}/api/v1/query?query={quote(promql, safe='')}"
    try:
        resp = await _client.get(url)
        resp.raise_for_status()
        body = resp.json()
    except httpx.HTTPError as exc:
        log.warning("[%s] %s: HTTP error: %s", deployment, alarm["id"], exc)
        return []
    if body.get("status") != "success":
        log.warning("[%s] %s: prometheus error: %s", deployment, alarm["id"], body.get("error"))
        return []

    rows = body.get("data", {}).get("result", []) or []
    alarm_id = alarm["id"]
    alarm_name = alarm.get("name", alarm_id)
    severity = alarm.get("severity", "high")
    threshold = alarm.get("threshold")
    metric_name = "alert_firing"
    fired_at_iso = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    context_url = _graph_url(promql)

    payloads: list[dict] = []
    for row in rows:
        labels = dict(row.get("metric", {}) or {})
        labels["__deployment__"] = deployment
        # value = [<unix_ts>, "<num>"]
        ts_pair = row.get("value") or [None, "1"]
        try:
            value = float(ts_pair[1])
        except (TypeError, ValueError):
            value = 1.0
        # If a comparison (`> 0`, `== 0`) returned a row at all that means the
        # condition matched; treat as firing. We surface the value too.
        entity_type, entity_value = _entity_from_labels(labels)
        payloads.append(
            {
                "_source": "prometheus",
                "fingerprint": _fingerprint(deployment, alarm_id, labels),
                "fired_at": fired_at_iso,
                "alarm_id": alarm_name,
                "severity": severity,
                "entity": {"type": entity_type, "value": entity_value},
                "metric": {
                    "name": metric_name,
                    "value": value,
                    "threshold": float(threshold) if threshold is not None else 0.0,
                },
                "context_url": context_url,
                "summary": f"{alarm_name} firing for {entity_type}={entity_value}",
                "raw_labels": {k: v for k, v in labels.items() if not k.startswith("__")},
            }
        )
    return payloads


async def _get_firing_alerts(deployment: str) -> list[dict]:
    location_re = LOCATIONS.get(deployment) or deployment
    started = time.monotonic()
    coros = [_run_one(deployment, location_re, a) for a in ALARMS]
    results = await asyncio.gather(*coros, return_exceptions=True)
    out: list[dict] = []
    for r in results:
        if isinstance(r, Exception):
            log.exception("alarm crashed: %s", r)
            continue
        out.extend(r)
    log.info("[%s] returned %d firing alerts in %.2fs", deployment, len(out), time.monotonic() - started)
    return out


@app.post("/mcp/{deployment}")
async def mcp_endpoint(deployment: str, request: Request) -> dict:
    body = await request.json()
    req_id = body.get("id")
    method = body.get("method")
    params = body.get("params", {}) or {}

    if method == "tools/list":
        return _ok(req_id, _tools_list())
    if method == "tools/call":
        if params.get("name") != "get_firing_alerts":
            return _ok(req_id, {"content": []})
        alerts = await _get_firing_alerts(deployment)
        return _ok(req_id, {"content": [{"type": "text", "text": json.dumps(alerts)}]})
    return _err(req_id, -32601, f"Method not found: {method}")


@app.get("/health")
def health() -> dict:
    return {"ok": True, "alarms_enabled": len(ALARMS), "deployments_known": list(LOCATIONS)}


@app.get("/alarms")
def list_alarms() -> dict:
    return {"alarms": [{"id": a["id"], "name": a.get("name"), "severity": a.get("severity")} for a in ALARMS]}
