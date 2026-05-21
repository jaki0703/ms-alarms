from __future__ import annotations

from fastapi import APIRouter, Depends, Header
from pydantic import BaseModel
from sqlalchemy.orm import Session

from app.db import get_session
from app.models import UiEvent

router = APIRouter(prefix="/api", tags=["events"])


class EventIn(BaseModel):
    event: str
    path: str | None = None


@router.post("/events", status_code=204)
def track_event(
    body: EventIn,
    session: Session = Depends(get_session),
    x_user: str = Header(default="anonymous", alias="X-User"),
) -> None:
    session.add(UiEvent(user_id=x_user, event=body.event, path=body.path))
    session.commit()
