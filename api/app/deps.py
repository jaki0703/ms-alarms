"""Common request dependencies — kept small and shared."""
from __future__ import annotations

from fastapi import Depends, Header, HTTPException
from sqlalchemy.orm import Session

from app.db import get_session
from app.models import View


def get_view(
    session: Session = Depends(get_session),
    x_view: str = Header(default="admin", alias="X-View"),
) -> View:
    """Resolve the active view from the X-View header. Defaults to 'admin'.

    Returns 404 if the named view doesn't exist — the UI is expected to ensure
    only valid views are sent.
    """
    view = session.get(View, x_view)
    if view is None:
        raise HTTPException(status_code=404, detail=f"unknown view: {x_view}")
    return view
