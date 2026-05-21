from __future__ import annotations

import uuid
from datetime import datetime

from sqlalchemy import (
    JSON,
    BigInteger,
    Boolean,
    DateTime,
    Float,
    ForeignKey,
    Index,
    String,
    Text,
    func,
)
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, relationship


def _uuid_str() -> str:
    return str(uuid.uuid4())


class Base(DeclarativeBase):
    pass


class Deployment(Base):
    __tablename__ = "deployments"

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    name: Mapped[str] = mapped_column(String, nullable=False)
    region: Mapped[str] = mapped_column(String, nullable=False)
    project: Mapped[str] = mapped_column(String, nullable=False)


class Alert(Base):
    __tablename__ = "alerts"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid_str)
    external_key: Mapped[str] = mapped_column(String, unique=True, nullable=False)
    fired_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    deployment_id: Mapped[str] = mapped_column(String(64), ForeignKey("deployments.id"))
    source: Mapped[str] = mapped_column(String, nullable=False)
    alarm_id: Mapped[str] = mapped_column(String, nullable=False)
    severity: Mapped[str] = mapped_column(String, nullable=False)
    entity_type: Mapped[str | None] = mapped_column(String, nullable=True)
    entity_value: Mapped[str | None] = mapped_column(String, nullable=True)
    metric_name: Mapped[str | None] = mapped_column(String, nullable=True)
    metric_value: Mapped[float | None] = mapped_column(Float, nullable=True)
    metric_threshold: Mapped[float | None] = mapped_column(Float, nullable=True)
    context_url: Mapped[str | None] = mapped_column(Text, nullable=True)
    raw: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    status: Mapped[str] = mapped_column(String, default="active", nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )

    deployment: Mapped[Deployment] = relationship("Deployment")
    feedback: Mapped[list["Feedback"]] = relationship("Feedback", back_populates="alert")

    __table_args__ = (
        Index("ix_alerts_deployment_fired_at", "deployment_id", "fired_at"),
        Index("ix_alerts_status_deployment", "status", "deployment_id"),
    )


class Feedback(Base):
    __tablename__ = "feedback"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid_str)
    alert_id: Mapped[str] = mapped_column(String(36), ForeignKey("alerts.id"))
    user_id: Mapped[str] = mapped_column(String, nullable=False)
    useful: Mapped[bool] = mapped_column(Boolean, nullable=False)
    comment: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )

    alert: Mapped[Alert] = relationship("Alert", back_populates="feedback")


class Subscription(Base):
    __tablename__ = "subscriptions"

    user_id: Mapped[str] = mapped_column(String, primary_key=True)
    deployment_id: Mapped[str] = mapped_column(
        String(64), ForeignKey("deployments.id"), primary_key=True
    )
    alarm_id: Mapped[str] = mapped_column(String, primary_key=True, default="*")


class View(Base):
    """A named lens onto the alarm data.

    The `admin` view is special: kind="admin", deployments empty (= all),
    cannot be deleted. Regular views are user-defined: pick a name and the
    deployments to watch. Feedback and stats are scoped per view.
    """
    __tablename__ = "views"

    name: Mapped[str] = mapped_column(String(64), primary_key=True)
    kind: Mapped[str] = mapped_column(String(16), nullable=False, default="regular")
    deployments: Mapped[list[str]] = mapped_column(JSON, nullable=False, default=list)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )


class UiEvent(Base):
    __tablename__ = "ui_events"

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    user_id: Mapped[str | None] = mapped_column(String, nullable=True)
    event: Mapped[str] = mapped_column(String, nullable=False)
    path: Mapped[str | None] = mapped_column(String, nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )
