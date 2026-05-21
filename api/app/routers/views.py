from __future__ import annotations

import re
from datetime import datetime

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db import get_session
from app.models import View

router = APIRouter(prefix="/api", tags=["views"])

NAME_RE = re.compile(r"^[a-zA-Z0-9_\- ]{1,40}$")


class ViewIn(BaseModel):
    name: str = Field(min_length=1, max_length=40)
    deployments: list[str] = Field(default_factory=list)


class ViewOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    name: str
    kind: str
    deployments: list[str]
    created_at: datetime


@router.get("/views", response_model=list[ViewOut])
def list_views(session: Session = Depends(get_session)) -> list[View]:
    return list(session.scalars(select(View).order_by(View.kind.desc(), View.name)))


@router.post("/views", response_model=ViewOut, status_code=201)
def create_view(body: ViewIn, session: Session = Depends(get_session)) -> View:
    if not NAME_RE.match(body.name):
        raise HTTPException(
            status_code=400,
            detail="Name must be 1–40 chars, letters/digits/spaces/underscores/hyphens only.",
        )
    if body.name.lower() == "admin":
        raise HTTPException(status_code=400, detail="'admin' is reserved.")
    if session.get(View, body.name) is not None:
        raise HTTPException(status_code=409, detail="A view with that name already exists.")
    view = View(name=body.name, kind="regular", deployments=body.deployments or [])
    session.add(view)
    session.commit()
    session.refresh(view)
    return view


class ViewPatch(BaseModel):
    deployments: list[str]


@router.patch("/views/{name}", response_model=ViewOut)
def update_view(
    name: str,
    body: ViewPatch,
    session: Session = Depends(get_session),
) -> View:
    view = session.get(View, name)
    if view is None:
        raise HTTPException(status_code=404, detail="View not found.")
    if view.kind == "admin":
        raise HTTPException(
            status_code=400,
            detail="Admin view always covers every deployment — cannot be edited.",
        )
    view.deployments = list(body.deployments)
    session.commit()
    session.refresh(view)
    return view


@router.delete("/views/{name}", status_code=204)
def delete_view(name: str, session: Session = Depends(get_session)) -> None:
    view = session.get(View, name)
    if view is None:
        raise HTTPException(status_code=404, detail="View not found.")
    if view.kind == "admin":
        raise HTTPException(status_code=400, detail="The admin view cannot be deleted.")
    session.delete(view)
    session.commit()
