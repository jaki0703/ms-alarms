from __future__ import annotations

import os
from functools import lru_cache
from pathlib import Path
from typing import Any

import yaml
from pydantic import BaseModel, Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class MCPServerConfig(BaseModel):
    name: str
    url: str
    auth_env: str
    tools: list[str] = Field(default_factory=list)
    type: str = "mcp"  # "mcp" or "grafana"

    @property
    def token(self) -> str | None:
        return os.environ.get(self.auth_env) or None


class DeploymentConfig(BaseModel):
    id: str
    name: str
    region: str
    project: str
    mcp_servers: list[MCPServerConfig] = Field(default_factory=list)


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    database_url: str = "sqlite:///./ms_alarms.db"
    deployments_file: str = "app/deployments.yaml"
    poll_interval_seconds: int = 30
    # When a (deployment, alarm_id) gets this many "not good" votes from a view
    # — and zero "good" votes — that pair is auto-snoozed for that view.
    snooze_negative_votes: int = 10
    # Limits for /api/alerts/mine response. The needs_review bucket gets the
    # lion's share; snoozed/graded are samples with full counts surfaced separately.
    max_needs_review: int = 500
    max_snoozed_sample: int = 30
    max_graded_sample: int = 30


@lru_cache
def get_settings() -> Settings:
    return Settings()


def load_deployments() -> list[DeploymentConfig]:
    path = Path(get_settings().deployments_file)
    if not path.exists():
        return []
    data: dict[str, Any] = yaml.safe_load(path.read_text()) or {}
    raw = data.get("deployments", {})
    result: list[DeploymentConfig] = []
    for dep_id, body in raw.items():
        result.append(DeploymentConfig(id=dep_id, **body))
    return result
