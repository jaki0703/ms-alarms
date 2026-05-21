from __future__ import annotations

from datetime import datetime, timezone

from pydantic import BaseModel, ConfigDict, field_serializer


def _to_utc_iso(dt: datetime) -> str:
    """Always emit ISO 8601 with a 'Z' suffix.

    SQLite via SQLAlchemy hands us tz-naive datetimes even when the column is
    declared `DateTime(timezone=True)`. We treat those as UTC (which is what the
    poller stores), normalize to UTC, and serialize with a Z so the browser
    parses them correctly instead of as local time.
    """
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


class AlertOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    fired_at: datetime
    deployment_id: str
    source: str
    alarm_id: str
    severity: str
    entity_type: str | None
    entity_value: str | None
    metric_name: str | None
    metric_value: float | None
    metric_threshold: float | None
    context_url: str | None
    status: str

    @field_serializer("fired_at")
    def _ser_fired_at(self, dt: datetime) -> str:
        return _to_utc_iso(dt)


class DeploymentOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    name: str
    region: str
    project: str
    # Sources for which `/verify` can compare against an upstream — populated
    # from deployments.yaml (e.g. ["grafana", "prometheus"]).
    verifiable_sources: list[str] = []


class MyAlertsCounts(BaseModel):
    needs_review: int
    snoozed: int
    graded: int


class MyAlertsOut(BaseModel):
    """Server-categorized response for /api/alerts/mine.

    Each list is bounded by its own limit (Settings.max_*); `counts` reflects
    full bucket sizes before slicing so the UI can show "showing 30 of N".
    """
    counts: MyAlertsCounts
    needs_review: list[AlertOut]
    snoozed: list[AlertOut]
    graded: list[AlertOut]
