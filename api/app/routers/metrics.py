from __future__ import annotations

from datetime import datetime, timedelta, timezone

from fastapi import APIRouter, Depends
from pydantic import BaseModel
from sqlalchemy import case, func, select
from sqlalchemy.orm import Session

from app.db import get_session
from app.deps import get_view
from app.models import Alert, Feedback, UiEvent, View

router = APIRouter(prefix="/api", tags=["metrics"])


class CountBucket(BaseModel):
    key: str
    count: int


class AlarmStat(BaseModel):
    alarm_id: str
    fires: int
    useful_votes: int
    not_useful_votes: int
    usefulness_ratio: float | None  # null when no votes


class DeploymentStat(BaseModel):
    deployment_id: str
    fires: int


class MetricsOut(BaseModel):
    view: str
    view_kind: str
    scoped_deployments: list[str]  # empty == all
    total_alerts: int
    by_source: list[CountBucket]
    by_severity: list[CountBucket]
    by_deployment: list[CountBucket]
    top_alarms: list[CountBucket]
    feedback_total: int
    feedback_useful: int
    feedback_not_useful: int
    usefulness_ratio: float | None
    weekly_active_users: int
    page_views_7d: int
    # Rich, view-scoped tables.
    top_deployments_by_alerts: list[DeploymentStat]
    most_useful_alarms: list[AlarmStat]
    least_useful_alarms: list[AlarmStat]


def _bucket(session: Session, column, dep_filter: list[str] | None) -> list[CountBucket]:
    q = select(column, func.count()).group_by(column).order_by(func.count().desc())
    if dep_filter:
        q = q.where(Alert.deployment_id.in_(dep_filter))
    rows = session.execute(q).all()
    return [CountBucket(key=str(k) if k is not None else "(none)", count=c) for k, c in rows]


@router.get("/metrics", response_model=MetricsOut)
def get_metrics(
    session: Session = Depends(get_session),
    view: View = Depends(get_view),
) -> MetricsOut:
    dep_filter = view.deployments or None  # None = no filter (admin)

    base_alert = select(Alert)
    if dep_filter:
        base_alert = base_alert.where(Alert.deployment_id.in_(dep_filter))

    total_alerts = session.scalar(
        select(func.count()).select_from(base_alert.subquery())
    ) or 0

    by_source = _bucket(session, Alert.source, dep_filter)
    by_severity = _bucket(session, Alert.severity, dep_filter)
    by_deployment = _bucket(session, Alert.deployment_id, dep_filter)

    top_alarms_q = (
        select(Alert.alarm_id, func.count())
        .group_by(Alert.alarm_id)
        .order_by(func.count().desc())
        .limit(10)
    )
    if dep_filter:
        top_alarms_q = top_alarms_q.where(Alert.deployment_id.in_(dep_filter))
    top_alarms = [
        CountBucket(key=a, count=c) for a, c in session.execute(top_alarms_q).all()
    ]

    # Feedback aggregates restricted to this view's votes only.
    fb_q = (
        select(Feedback.useful, func.count())
        .where(Feedback.user_id == view.name)
        .group_by(Feedback.useful)
    )
    fb_rows = session.execute(fb_q).all()
    useful = sum(c for v, c in fb_rows if v)
    not_useful = sum(c for v, c in fb_rows if not v)
    total_fb = useful + not_useful
    usefulness_ratio = (useful / total_fb) if total_fb else None

    week_ago = datetime.now(timezone.utc) - timedelta(days=7)
    weekly_active_users = session.scalar(
        select(func.count(func.distinct(UiEvent.user_id))).where(UiEvent.created_at >= week_ago)
    ) or 0
    page_views_7d = session.scalar(
        select(func.count())
        .select_from(UiEvent)
        .where(UiEvent.event == "page_view", UiEvent.created_at >= week_ago)
    ) or 0

    # --- Per-view stats tables ---

    top_dep_q = (
        select(Alert.deployment_id, func.count().label("c"))
        .group_by(Alert.deployment_id)
        .order_by(func.count().desc())
        .limit(10)
    )
    if dep_filter:
        top_dep_q = top_dep_q.where(Alert.deployment_id.in_(dep_filter))
    top_deployments_by_alerts = [
        DeploymentStat(deployment_id=d, fires=c) for d, c in session.execute(top_dep_q).all()
    ]

    # Aggregate by alarm_id, joining feedback (this view's only).
    useful_int = case((Feedback.useful.is_(True), 1), else_=0)
    not_useful_int = case((Feedback.useful.is_(False), 1), else_=0)

    alarm_stats_q = (
        select(
            Alert.alarm_id.label("alarm_id"),
            func.count(func.distinct(Alert.id)).label("fires"),
            func.coalesce(func.sum(useful_int), 0).label("useful_votes"),
            func.coalesce(func.sum(not_useful_int), 0).label("not_useful_votes"),
        )
        .select_from(Alert)
        .join(
            Feedback,
            (Feedback.alert_id == Alert.id) & (Feedback.user_id == view.name),
            isouter=True,
        )
        .group_by(Alert.alarm_id)
    )
    if dep_filter:
        alarm_stats_q = alarm_stats_q.where(Alert.deployment_id.in_(dep_filter))

    alarm_rows = session.execute(alarm_stats_q).all()

    def _ratio(u: int, n: int) -> float | None:
        total = u + n
        return (u / total) if total else None

    alarm_stats = [
        AlarmStat(
            alarm_id=r.alarm_id,
            fires=int(r.fires),
            useful_votes=int(r.useful_votes),
            not_useful_votes=int(r.not_useful_votes),
            usefulness_ratio=_ratio(int(r.useful_votes), int(r.not_useful_votes)),
        )
        for r in alarm_rows
    ]

    voted = [s for s in alarm_stats if s.usefulness_ratio is not None]
    most_useful = sorted(
        voted,
        key=lambda s: (-(s.usefulness_ratio or 0), -(s.useful_votes + s.not_useful_votes)),
    )[:10]
    least_useful = sorted(
        voted,
        key=lambda s: ((s.usefulness_ratio or 1), -(s.useful_votes + s.not_useful_votes)),
    )[:10]

    return MetricsOut(
        view=view.name,
        view_kind=view.kind,
        scoped_deployments=list(view.deployments or []),
        total_alerts=total_alerts,
        by_source=by_source,
        by_severity=by_severity,
        by_deployment=by_deployment,
        top_alarms=top_alarms,
        feedback_total=total_fb,
        feedback_useful=useful,
        feedback_not_useful=not_useful,
        usefulness_ratio=usefulness_ratio,
        weekly_active_users=weekly_active_users,
        page_views_7d=page_views_7d,
        top_deployments_by_alerts=top_deployments_by_alerts,
        most_useful_alarms=most_useful,
        least_useful_alarms=least_useful,
    )
