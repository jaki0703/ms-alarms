"""Categorized my-alerts endpoint scoped to the current view.

Returns three pre-sorted, length-bounded buckets so the UI never has to
client-side partition a flat list. All buckets are ordered by fired_at desc.
"""
from __future__ import annotations

from fastapi import APIRouter, Depends
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.config import get_settings
from app.db import get_session
from app.deps import get_view
from app.models import Alert, Feedback, View
from app.routers.snooze import compute_snoozed_pairs
from app.schemas import AlertOut, MyAlertsCounts, MyAlertsOut

router = APIRouter(prefix="/api", tags=["my-alerts"])


@router.get("/alerts/mine", response_model=MyAlertsOut)
def my_alerts(
    session: Session = Depends(get_session),
    view: View = Depends(get_view),
) -> MyAlertsOut:
    """Alerts in scope, pre-bucketed by review status.

    - `needs_review`: ungraded, not snoozed — the pile to actively work through.
      Diversity-ordered so the top spans many alarm pairs even when one pair
      is firing 100x more than the others.
    - `snoozed`: ungraded but in a snoozed (deployment, alarm_id) pair — kept
      in a small sample so the user can audit; full count is in `counts`.
    - `graded`: this view has already voted on the alert.
    """
    settings = get_settings()
    snoozed_pairs = compute_snoozed_pairs(session, view.name, settings.snooze_negative_votes)

    stmt = (
        select(Alert, Feedback.id.label("fb_id"))
        .join(
            Feedback,
            (Feedback.alert_id == Alert.id) & (Feedback.user_id == view.name),
            isouter=True,
        )
        .where(Alert.status == "active")
        .order_by(Alert.fired_at.desc())
    )
    if view.deployments:
        stmt = stmt.where(Alert.deployment_id.in_(view.deployments))

    rows = session.execute(stmt).all()

    needs_review: list[Alert] = []
    snoozed: list[Alert] = []
    graded: list[Alert] = []
    for alert, fb_id in rows:
        if fb_id is not None:
            graded.append(alert)
        elif (alert.deployment_id, alert.alarm_id) in snoozed_pairs:
            snoozed.append(alert)
        else:
            needs_review.append(alert)

    return MyAlertsOut(
        counts=MyAlertsCounts(
            needs_review=len(needs_review),
            snoozed=len(snoozed),
            graded=len(graded),
        ),
        needs_review=[AlertOut.model_validate(a) for a in needs_review[: settings.max_needs_review]],
        snoozed=[AlertOut.model_validate(a) for a in snoozed[: settings.max_snoozed_sample]],
        graded=[AlertOut.model_validate(a) for a in graded[: settings.max_graded_sample]],
    )
