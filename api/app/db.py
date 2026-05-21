from __future__ import annotations

from collections.abc import Iterator

from sqlalchemy import create_engine
from sqlalchemy.orm import Session, sessionmaker

from app.config import get_settings

_url = get_settings().database_url
_connect_args: dict = {}
if _url.startswith("sqlite"):
    _connect_args = {"check_same_thread": False}

engine = create_engine(_url, pool_pre_ping=True, future=True, connect_args=_connect_args)
SessionLocal = sessionmaker(bind=engine, autoflush=False, autocommit=False, future=True)


def create_tables() -> None:
    """Create all tables if they don't exist. Used in native mode (no Alembic)."""
    from app.models import Base, View

    Base.metadata.create_all(bind=engine)

    # Bootstrap the admin view (idempotent) so the app always has at least one
    # selectable identity on first run.
    with SessionLocal() as session:
        if session.get(View, "admin") is None:
            session.add(View(name="admin", kind="admin", deployments=[]))
            session.commit()


def get_session() -> Iterator[Session]:
    session = SessionLocal()
    try:
        yield session
    finally:
        session.close()
