from __future__ import annotations

import hashlib
import logging
from typing import Any

import httpx

from app.config import MCPServerConfig
from app.mcp_client import MCPError

log = logging.getLogger(__name__)

_RULES_PATH = "/api/v1/rules"
_ALERTMANAGER_PATH = "/api/alertmanager/grafana/api/v2/alerts"


def parse_alertmanager_alert(gf: dict, base_url: str = "") -> dict:
    """Parse one Alertmanager v2 / Grafana webhook alert object into a normalizer-ready dict.

    Compatible with both the Alertmanager REST response and Grafana's unified
    alerting webhook payload — both use the same alert object shape.
    """
    from urllib.parse import urlparse, urlunparse

    labels = gf.get("labels", {}) or {}
    annotations = gf.get("annotations", {}) or {}
    folder = (labels.get("grafana_folder") or "").lower()
    source = "a2px" if "a2px" in folder else "elk"

    entity_type: str | None = None
    entity_value: str | None = None
    for key in ("sender", "esme_id", "gt", "brand", "sender_id"):
        if labels.get(key):
            entity_type = key
            entity_value = labels[key]
            break
    if not entity_value:
        entity_type = "alert"
        entity_value = labels.get("alertname", "unknown")

    gen_url = gf.get("generatorURL") or ""
    if gen_url and base_url:
        parsed = urlparse(gen_url)
        if parsed.hostname in ("localhost", "127.0.0.1"):
            pub = urlparse(base_url)
            gen_url = urlunparse((pub.scheme, pub.netloc, parsed.path, parsed.params, parsed.query, parsed.fragment))

    return {
        "_source": source,
        "fingerprint": gf.get("fingerprint"),
        "fired_at": gf.get("startsAt"),
        "alarm_id": labels.get("alertname", "unknown"),
        "severity": (labels.get("severity") or "high").lower(),
        "entity": {"type": entity_type, "value": entity_value},
        "metric": {"name": "alert_active", "value": 1, "threshold": 1},
        "context_url": gen_url or None,
        "summary": annotations.get("summary"),
    }


SOURCES_COVERED = frozenset({"elk", "a2px"})


class GrafanaServer:
    # The Rules API returns all rule groups, including rules with zero firing
    # instances. A successful response with no Alerting-state instances means
    # both sources are quiet — used by the poller to resolve stale rows.
    sources_covered = SOURCES_COVERED

    """Direct Grafana alerts client. Same interface as MCPServer so the poller
    doesn't care whether a deployment is served via MCP or direct REST.

    Exposes a synthetic `get_firing_alerts` "tool" that hits Grafana's
    Alerting Rules API (`/api/v1/rules`) and returns one normalized-ready dict
    per Alerting-state alert instance.
    """

    def __init__(self, config: MCPServerConfig, timeout: float = 20.0) -> None:
        self.config = config
        self._base_url = config.url.rstrip("/")
        headers = {"Accept": "application/json"}
        if config.token:
            headers["Authorization"] = f"Bearer {config.token}"
        self._client = httpx.AsyncClient(
            timeout=timeout,
            headers=headers,
            follow_redirects=True,
        )
        self._available_tools: set[str] | None = None

    async def aclose(self) -> None:
        await self._client.aclose()

    async def discover(self) -> set[str]:
        """Trust the configured tools list. We deliberately skip a separate
        auth probe — different service accounts have different scopes and
        endpoints like /api/user often 403 even when the alerts endpoint works.
        The first poll cycle exercises the real path; any auth issue surfaces
        there and is caught by the poller as a silent deployment.
        """
        declared = set(self.config.tools) or {"get_firing_alerts"}
        self._available_tools = declared & {"get_firing_alerts"}
        log.info(
            "[grafana] %s: tools=%s (auth verified at first poll)",
            self.config.name,
            sorted(self._available_tools),
        )
        return self._available_tools

    async def call_tool(self, name: str, arguments: dict[str, Any] | None = None) -> list[dict]:
        if self._available_tools is None:
            await self.discover()
        assert self._available_tools is not None
        if name not in self._available_tools:
            return []

        try:
            resp = await self._client.get(self._base_url + _RULES_PATH)
            # Older Grafana versions (pre-unified-alerting) return 404 for
            # /api/v1/rules. Fall back to the Alertmanager endpoint which
            # works on all supported versions.
            if resp.status_code == 404:
                log.info(
                    "[grafana] %s: /api/v1/rules not found, falling back to Alertmanager endpoint",
                    self.config.name,
                )
                resp = await self._client.get(self._base_url + _ALERTMANAGER_PATH)
            resp.raise_for_status()
        except httpx.HTTPError as exc:
            raise MCPError(f"{self.config.name}: grafana fetch failed: {exc}") from exc

        try:
            raw = resp.json()
        except ValueError as exc:
            raise MCPError(f"{self.config.name}: grafana returned non-JSON: {exc}") from exc

        # Alertmanager fallback path — flat list of alert instances.
        if isinstance(raw, list) and raw and "status" in raw[0]:
            alerts = []
            for gf in raw:
                if gf.get("status", {}).get("state") != "active":
                    continue
                alerts.append(self._alertmanager_payload(gf))
            return alerts

        # /api/v1/rules path — flat list of folder objects.
        # Guard against Prometheus-compat shape {"data": {"groups": [...]}}
        # that some Grafana versions return on this path.
        if isinstance(raw, dict):
            groups = (raw.get("data") or {}).get("groups") or []
            raw = [{"folderTitle": "", "groups": groups}]

        alerts: list[dict] = []
        for folder in raw:
            folder_title = folder.get("folderTitle") or ""
            for group in folder.get("groups") or []:
                for rule in group.get("rules") or []:
                    rule_uid = rule.get("uid") or ""
                    for instance in rule.get("alerts") or []:
                        if instance.get("state") != "Alerting":
                            continue
                        alerts.append(self._to_payload(instance, rule_uid, folder_title))
        return alerts

    def _alertmanager_payload(self, gf: dict) -> dict:
        return parse_alertmanager_alert(gf, self._base_url)

    def _to_payload(self, instance: dict, rule_uid: str, folder_title: str) -> dict:
        labels = instance.get("labels", {}) or {}
        annotations = instance.get("annotations", {}) or {}

        # Instance label takes priority; outer folderTitle as fallback.
        folder = (labels.get("grafana_folder") or folder_title or "").lower()
        source = "a2px" if "a2px" in folder else "elk"

        # Prefer a meaningful entity label; fall back to alertname.
        entity_type: str | None = None
        entity_value: str | None = None
        for key in ("sender", "esme_id", "gt", "brand", "sender_id"):
            if labels.get(key):
                entity_type = key
                entity_value = labels[key]
                break
        if not entity_value:
            entity_type = "alert"
            entity_value = labels.get("alertname", "unknown")

        context_url = (
            f"{self._base_url}/alerting/grafana/{rule_uid}/view"
            if rule_uid
            else None
        )

        # Stable per-instance identity: rule UID + full label set (sorted).
        # Excludes activeAt so the key doesn't drift across re-evaluations.
        label_sig = "|".join(f"{k}={v}" for k, v in sorted(labels.items()))
        fingerprint = hashlib.sha256(f"{rule_uid}:{label_sig}".encode()).hexdigest()

        return {
            "_source": source,
            "fingerprint": fingerprint,
            "fired_at": instance.get("activeAt"),
            "alarm_id": labels.get("alertname", "unknown"),
            "severity": (labels.get("severity") or "high").lower(),
            "entity": {"type": entity_type, "value": entity_value},
            "metric": {
                "name": "alert_active",
                "value": 1,
                "threshold": 1,
            },
            "context_url": context_url,
            "summary": annotations.get("summary"),
        }
