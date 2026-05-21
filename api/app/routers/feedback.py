from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db import get_session
from app.deps import get_view
from app.models import Alert, Feedback, View

router = APIRouter(prefix="/api", tags=["feedback"])


class FeedbackIn(BaseModel):
    useful: bool
    comment: str | None = None


class FeedbackOut(BaseModel):
    id: str
    alert_id: str
    view: str  # the view that recorded the vote
    useful: bool


def _to_out(fb: Feedback) -> FeedbackOut:
    return FeedbackOut(id=fb.id, alert_id=fb.alert_id, view=fb.user_id, useful=fb.useful)


@router.post("/alerts/{alert_id}/feedback", response_model=FeedbackOut)
def submit_feedback(
    alert_id: str,
    body: FeedbackIn,
    session: Session = Depends(get_session),
    view: View = Depends(get_view),
) -> FeedbackOut:
    alert = session.get(Alert, alert_id)
    if alert is None:
        raise HTTPException(status_code=404, detail="alert not found")

    # One feedback per (view, alert) — overwrite if it already exists. The
    # underlying column is still called user_id; we store the view name in it.
    existing = session.scalar(
        select(Feedback).where(
            Feedback.alert_id == alert_id,
            Feedback.user_id == view.name,
        )
    )
    if existing is not None:
        existing.useful = body.useful
        existing.comment = body.comment
    else:
        fb = Feedback(alert_id=alert_id, user_id=view.name, useful=body.useful, comment=body.comment)
        session.add(fb)

    # Resolve the alert and free the external_key slot so the same alarm
    # re-firing in Grafana will be captured as a fresh record.
    if alert.status == "active" and not alert.external_key.endswith("|acked"):
        alert.external_key = alert.external_key + "|acked"
        alert.status = "resolved"

    session.commit()
    if existing is None:
        session.refresh(fb)
        return _to_out(fb)
    return _to_out(existing)


@router.delete("/feedback/me", status_code=204)
def reset_my_feedback(
    session: Session = Depends(get_session),
    view: View = Depends(get_view),
) -> None:
    """Wipe all feedback rows submitted by the active view."""
    session.query(Feedback).filter_by(user_id=view.name).delete()
    session.commit()


@router.get("/feedback/me", response_model=dict[str, bool])
def my_feedback(
    session: Session = Depends(get_session),
    view: View = Depends(get_view),
) -> dict[str, bool]:
    """All feedback by the active view, keyed by alert_id."""
    rows = session.scalars(select(Feedback).where(Feedback.user_id == view.name))
    return {str(f.alert_id): f.useful for f in rows}


@router.get("/alerts/{alert_id}/feedback", response_model=FeedbackOut | None)
def get_feedback(
    alert_id: str,
    session: Session = Depends(get_session),
    view: View = Depends(get_view),
) -> FeedbackOut | None:
    fb = session.scalar(
        select(Feedback).where(Feedback.alert_id == alert_id, Feedback.user_id == view.name)
    )
    return _to_out(fb) if fb is not None else None
