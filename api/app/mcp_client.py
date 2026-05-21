from __future__ import annotations

import itertools
import json
import logging
from typing import Any

import httpx

from app.config import DeploymentConfig, MCPServerConfig

log = logging.getLogger(__name__)


class MCPError(Exception):
    """Raised when an MCP server returns an error or is unreachable."""


class MCPServer:
    # Single source per MCP server (derived from server name in poller).
    sources_covered: frozenset[str] | None = None

    """Minimal JSON-RPC 2.0 MCP client over HTTP.

    Supports:
      - tools/list  (capability discovery)
      - tools/call  (invoke a tool)

    Richer transports (stdio, SSE) are intentionally out of scope — Infobip's MCP
    servers expose HTTP endpoints for this build.
    """

    def __init__(self, config: MCPServerConfig, timeout: float = 15.0) -> None:
        self.config = config
        self._id_counter = itertools.count(1)
        self._url = config.url
        self._client = httpx.AsyncClient(
            timeout=timeout,
            headers=self._auth_headers(),
            follow_redirects=True,
        )
        self._available_tools: set[str] | None = None

    def _auth_headers(self) -> dict[str, str]:
        token = self.config.token
        headers = {"Content-Type": "application/json"}
        if token:
            headers["Authorization"] = f"Bearer {token}"
        return headers

    async def aclose(self) -> None:
        await self._client.aclose()

    async def _rpc(self, method: str, params: dict[str, Any] | None = None) -> Any:
        request = {
            "jsonrpc": "2.0",
            "id": next(self._id_counter),
            "method": method,
            "params": params or {},
        }
        try:
            resp = await self._client.post(self._url, json=request)
            resp.raise_for_status()
        except httpx.HTTPError as exc:
            raise MCPError(f"{self.config.name}: transport error: {exc}") from exc
        body = resp.json()
        if "error" in body:
            raise MCPError(f"{self.config.name}: {body['error']}")
        return body.get("result", {})

    async def discover(self) -> set[str]:
        """Call tools/list and intersect with what the registry declared."""
        try:
            result = await self._rpc("tools/list")
        except MCPError as exc:
            log.warning("[mcp] %s: discovery failed: %s", self.config.name, exc)
            self._available_tools = set()
            return self._available_tools

        server_tools = {t["name"] for t in result.get("tools", [])}
        declared = set(self.config.tools)
        usable = server_tools & declared
        missing = declared - server_tools
        if missing:
            log.warning(
                "[mcp] %s: declared tools not exposed by server: %s",
                self.config.name,
                sorted(missing),
            )
        log.info("[mcp] %s: tools=%s", self.config.name, sorted(usable))
        self._available_tools = usable
        return usable

    async def call_tool(self, name: str, arguments: dict[str, Any] | None = None) -> list[dict]:
        """Call a tool and return a list of alert dicts parsed from its text content.

        Raises MCPError on transport/RPC failure so callers can distinguish
        "server is silent" from "server responded with no alerts".
        """
        if self._available_tools is None:
            await self.discover()
        assert self._available_tools is not None
        if name not in self._available_tools:
            return []

        result = await self._rpc(
            "tools/call",
            {"name": name, "arguments": arguments or {}},
        )

        content = result.get("content", [])
        alerts: list[dict] = []
        for part in content:
            if part.get("type") != "text":
                continue
            try:
                parsed = json.loads(part["text"])
            except (KeyError, json.JSONDecodeError) as exc:
                log.warning(
                    "[mcp] %s/%s: non-JSON text content: %s",
                    self.config.name,
                    name,
                    exc,
                )
                continue
            if isinstance(parsed, list):
                alerts.extend(parsed)
            elif isinstance(parsed, dict):
                alerts.append(parsed)
        return alerts


def _make_server(cfg: MCPServerConfig):
    if cfg.type == "grafana":
        from app.grafana_server import GrafanaServer

        return GrafanaServer(cfg)
    return MCPServer(cfg)


class MCPRegistry:
    """Holds one server per configured source, keyed by deployment.

    Server types (MCP JSON-RPC vs direct Grafana REST) implement the same
    discover() / call_tool() / aclose() interface so the poller is agnostic.
    """

    def __init__(self, deployments: list[DeploymentConfig]) -> None:
        self.deployments = deployments
        self.servers: dict[str, list] = {
            dep.id: [_make_server(s) for s in dep.mcp_servers] for dep in deployments
        }

    async def discover_all(self) -> None:
        import asyncio
        all_servers = [s for servers in self.servers.values() for s in servers]
        await asyncio.gather(*[s.discover() for s in all_servers], return_exceptions=True)

    async def aclose(self) -> None:
        for servers in self.servers.values():
            for server in servers:
                await server.aclose()

    def for_deployment(self, deployment_id: str) -> list[MCPServer]:
        return self.servers.get(deployment_id, [])
