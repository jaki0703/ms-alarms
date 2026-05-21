"""initial schema

Revision ID: 0001
Revises:
Create Date: 2026-04-23

"""
from __future__ import annotations

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision = "0001"
down_revision = None
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("CREATE EXTENSION IF NOT EXISTS pgcrypto")

    op.create_table(
        "deployments",
        sa.Column("id", sa.String(), primary_key=True),
        sa.Column("name", sa.String(), nullable=False),
        sa.Column("region", sa.String(), nullable=False),
        sa.Column("project", sa.String(), nullable=False),
    )

    op.create_table(
        "alerts",
        sa.Column(
            "id",
            postgresql.UUID(as_uuid=True),
            primary_key=True,
            server_default=sa.text("gen_random_uuid()"),
        ),
        sa.Column("external_key", sa.String(), nullable=False, unique=True),
        sa.Column("fired_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("deployment_id", sa.String(), sa.ForeignKey("deployments.id")),
        sa.Column("source", sa.String(), nullable=False),
        sa.Column("alarm_id", sa.String(), nullable=False),
        sa.Column("severity", sa.String(), nullable=False),
        sa.Column("entity_type", sa.String()),
        sa.Column("entity_value", sa.String()),
        sa.Column("metric_name", sa.String()),
        sa.Column("metric_value", sa.Float()),
        sa.Column("metric_threshold", sa.Float()),
        sa.Column("context_url", sa.Text()),
        sa.Column("raw", postgresql.JSONB()),
        sa.Column("status", sa.String(), nullable=False, server_default="active"),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.text("now()"),
        ),
    )
    op.create_index("ix_alerts_deployment_fired_at", "alerts", ["deployment_id", "fired_at"])
    op.create_index("ix_alerts_status_deployment", "alerts", ["status", "deployment_id"])

    op.create_table(
        "feedback",
        sa.Column(
            "id",
            postgresql.UUID(as_uuid=True),
            primary_key=True,
            server_default=sa.text("gen_random_uuid()"),
        ),
        sa.Column("alert_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("alerts.id")),
        sa.Column("user_id", sa.String(), nullable=False),
        sa.Column("useful", sa.Boolean(), nullable=False),
        sa.Column("comment", sa.Text()),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.text("now()"),
        ),
    )

    op.create_table(
        "subscriptions",
        sa.Column("user_id", sa.String(), primary_key=True),
        sa.Column(
            "deployment_id",
            sa.String(),
            sa.ForeignKey("deployments.id"),
            primary_key=True,
        ),
        sa.Column("alarm_id", sa.String(), primary_key=True, server_default="*"),
    )

    op.create_table(
        "ui_events",
        sa.Column("id", sa.BigInteger(), primary_key=True, autoincrement=True),
        sa.Column("user_id", sa.String()),
        sa.Column("event", sa.String(), nullable=False),
        sa.Column("path", sa.String()),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.text("now()"),
        ),
    )


def downgrade() -> None:
    op.drop_table("ui_events")
    op.drop_table("subscriptions")
    op.drop_table("feedback")
    op.drop_index("ix_alerts_status_deployment", table_name="alerts")
    op.drop_index("ix_alerts_deployment_fired_at", table_name="alerts")
    op.drop_table("alerts")
    op.drop_table("deployments")
