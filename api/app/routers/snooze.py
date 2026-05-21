from __future__ import annotations

from fastapi import APIRouter, Depends
from pydantic import BaseModel
from sqlalchemy import case, func, select
from sqlalchemy.orm import Session

from app.config import get_settings
from app.db import get_session
from app.deps import get_view
from app.models import Alert, Feedback, View

router = APIRouter(prefix="/api", tags=["snooze"])


class SnoozedPair(BaseModel):
    deployment_id: str
    alarm_id: str
    not_good_votes: int


class SnoozedOut(BaseModel):
    threshold: int
    pairs: list[SnoozedPair]


def compute_snoozed_pairs(
    session: Session, view_name: str, threshold: int
) -> dict[tuple[str, str], int]:
    """Return {(deployment_id, alarm_id) -> not_good_votes} for the given view.

    A pair is "snoozed" when its 👎 count from this view is ≥ threshold AND
    the view has cast zero 👍 on any alert of that pair. Shared by the snooze
    router and the my-alerts categorization endpoint.
    """
    pos_int = case((Feedback.useful.is_(True), 1), else_=0)
    neg_int = case((Feedback.useful.is_(False), 1), else_=0)
    q = (
        select(
            Alert.deployment_id,
            Alert.alarm_id,
            func.coalesce(func.sum(neg_int), 0).label("neg"),
        )
        .join(Feedback, Feedback.alert_id == Alert.id)
        .where(Feedback.user_id == view_name)
        .group_by(Alert.deployment_id, Alert.alarm_id)
        .having(
            (func.coalesce(func.sum(pos_int), 0) == 0)
            & (func.coalesce(func.sum(neg_int), 0) >= threshold)
        )
    )
    return {(r.deployment_id, r.alarm_id): int(r.neg) for r in session.execute(q).all()}


@router.get("/snoozed", response_model=SnoozedOut)
def list_snoozed(
    session: Session = Depends(get_session),
    view: View = Depends(get_view),
) -> SnoozedOut:
    """Pairs that should be hidden from the active backlog for this view."""
    threshold = get_settings().snooze_negative_votes
    pairs = compute_snoozed_pairs(session, view.name, threshold)
    return SnoozedOut(
        threshold=threshold,
        pairs=[
            SnoozedPair(deployment_id=d, alarm_id=a, not_good_votes=n)
            for (d, a), n in pairs.items()
        ],
    )
