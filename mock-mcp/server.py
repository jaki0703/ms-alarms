"""Mock MCP server for the hackathon demo.

Exposes two endpoints that pretend to be per-deployment MCP servers:
  POST /mcp/smart-ph/elk
  POST /mcp/smart-ph/a2px

Responds to JSON-RPC 2.0 methods:
  - tools/list      → advertises `get_firing_alerts`
  - tools/call      → returns a small rotating set of fake alerts

The alerts are plausible shapes matching the MS alarms described on Confluence —
not real data. Swap the URLs in deployments.yaml for real Infobip MCP endpoints
when they're available.
"""
from __future__ import annotations

import json
import time
from typing import Any

from fastapi import FastAPI, Request

app = FastAPI()


def _ok(req_id: Any, result: dict) -> dict:
    return {"jsonrpc": "2.0", "id": req_id, "result": result}


def _tools_list() -> dict:
    return {
        "tools": [
            {
                "name": "get_firing_alerts",
                "description": "Return currently firing alerts for this deployment/source.",
                "inputSchema": {"type": "object", "properties": {}},
            }
        ]
    }


def _alerts_for(source: str, deployment: str) -> list[dict]:
    now = int(time.time())
    # Rotate entity values so the UI shows movement when polled repeatedly.
    rotator = now // 60
    if source == "elk":
        return [
            {
                "fired_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(now - 120)),
                "alarm_id": "new_sender_id_connected",
                "severity": "high",
                "entity": {"type": "sender_id", "value": f"SNDR-{rotator % 7 + 10}"},
                "metric": {"name": "hit_count", "value": 1423, "threshold": 1000},
                "context_url": f"https://ph-{deployment}-grafana.ib-inet.com/d/abc",
            },
            {
                "fired_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(now - 45)),
                "alarm_id": "disconnect_of_gt_ss7_mo",
                "severity": "low",
                "entity": {"type": "gt", "value": f"GT-{rotator % 3 + 1}"},
                "metric": {"name": "disconnect_count", "value": 3, "threshold": 1},
                "context_url": f"https://ph-{deployment}-grafana.ib-inet.com/d/xyz",
            },
        ]
    if source == "a2px":
        return [
            {
                "fired_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(now - 200)),
                "alarm_id": "sender_unknown_segment_high_hit_count",
                "severity": "high",
                "entity": {"type": "sender_id", "value": f"BRAND-{rotator % 4}"},
                "metric": {"name": "hit_count", "value": 12345, "threshold": 10000},
                "context_url": f"https://ph-{deployment}-grafana.ib-inet.com/d/a2px",
            }
        ]
    return []


def _tools_call(params: dict, source: str, deployment: str) -> dict:
    name = params.get("name")
    if name != "get_firing_alerts":
        return {"content": []}
    alerts = _alerts_for(source, deployment)
    return {"content": [{"type": "text", "text": json.dumps(alerts)}]}


async def _handle(request: Request, deployment: str, source: str) -> dict:
    body = await request.json()
    req_id = body.get("id")
    method = body.get("method")
    params = body.get("params", {}) or {}

    if method == "tools/list":
        return _ok(req_id, _tools_list())
    if method == "tools/call":
        return _ok(req_id, _tools_call(params, source, deployment))
    return {
        "jsonrpc": "2.0",
        "id": req_id,
        "error": {"code": -32601, "message": f"Method not found: {method}"},
    }


@app.post("/mcp/{deployment}/{source}")
async def mcp_endpoint(deployment: str, source: str, request: Request) -> dict:
    return await _handle(request, deployment, source)


@app.get("/health")
def health() -> dict:
    return {"ok": True}
