# backend/main.py

"""FastAPI entry point for Cloud Nexus backend.

Provides health, stats, ingestion, and chat endpoints.
"""

import asyncio
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from config.settings import CORS_ORIGINS
from backend.warmup import warmup_models
from backend.routers import health, stats, ingest, chat


@asynccontextmanager
async def lifespan(app: FastAPI):
    await asyncio.to_thread(warmup_models)
    yield


app = FastAPI(title="Cloud Nexus Backend", version="0.1.0", lifespan=lifespan)

app.add_middleware(
    CORSMiddleware,
    allow_origins=CORS_ORIGINS,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(health.router)
app.include_router(stats.router)
app.include_router(ingest.router)
app.include_router(chat.router)
