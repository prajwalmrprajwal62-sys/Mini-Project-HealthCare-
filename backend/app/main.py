"""FastAPI application entry point for CardioReport-Kannada."""

from __future__ import annotations

from contextlib import asynccontextmanager
from typing import AsyncIterator

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles

from . import config
from .api.routes import router
from .db import connect, init_db
from .services.pipeline import get_recording_row, process_recording, seed_sample_catalog


@asynccontextmanager
async def lifespan(_: FastAPI) -> AsyncIterator[None]:
    init_db()
    seed_sample_catalog()
    # Process MIT-BIH Record 100 once on first boot so the dashboard opens with real verified data.
    with connect() as conn:
        rec100 = get_recording_row(conn, "mitdb_100")
        needs_initial = rec100 is not None and rec100.get("processing_status") != "processed"
    if needs_initial:
        try:
            process_recording("mitdb_100")
        except Exception:
            # Keep server starting cleanly even if bundled sample files are absent.
            pass
    yield


app = FastAPI(
    title=config.APP_NAME,
    description=(
        f"{config.APP_SUBTITLE}. {config.SAFETY_STATEMENT_EN}"
    ),
    version=config.APP_VERSION,
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=config.CORS_ORIGINS,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(router)
app.mount("/outputs/strips", StaticFiles(directory=str(config.STRIPS_DIR)), name="strips")


@app.get("/")
def root() -> dict[str, str]:
    return {
        "app": config.APP_NAME,
        "version": config.APP_VERSION_LABEL,
        "notice": config.SAFETY_STATEMENT_EN,
        "api_health": "/api/health",
    }
