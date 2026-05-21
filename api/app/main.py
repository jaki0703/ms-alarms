from __future__ import annotations

import logging
import os
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.db import create_tables
from app.poller import Poller
from app.routers import alerts as alerts_router
from app.routers import events as events_router
from app.routers import feedback as feedback_router
from app.routers import metrics as metrics_router
from app.routers import snooze as snooze_router
from app.routers import subscriptions as subscriptions_router
from app.routers import verify as verify_router
from app.routers import views as views_router
from app.routers import webhooks as webhooks_router

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")

# Populate os.environ from .env so MCPServerConfig.token picks up tokens even
# when the process was not launched with the vars already in the shell env.
_env_file = Path(__file__).parent.parent / ".env"
if _env_file.exists():
    for _line in _env_file.read_text().splitlines():
        _line = _line.strip()
        if _line and not _line.startswith("#") and "=" in _line:
            _k, _, _v = _line.partition("=")
            os.environ.setdefault(_k.strip(), _v.strip())

_poller: Poller | None = None


@asynccontextmanager
async def lifespan(app: FastAPI):
    global _poller
    create_tables()
    _poller = Poller()
    await _poller.start()
    try:
        yield
    finally:
        if _poller is not None:
            await _poller.stop()


app = FastAPI(title="MS Alarms API", lifespan=lifespan)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
    expose_headers=["*"],
)

app.include_router(alerts_router.router)
app.include_router(feedback_router.router)
app.include_router(metrics_router.router)
app.include_router(snooze_router.router)
app.include_router(events_router.router)
app.include_router(subscriptions_router.router)
app.include_router(verify_router.router)
app.include_router(views_router.router)
app.include_router(webhooks_router.router)


@app.get("/health")
def health() -> dict:
    return {"ok": True}
