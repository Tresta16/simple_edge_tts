from __future__ import annotations

from fastapi import APIRouter

from backend.app.api.routes import files, health, tts_jobs, voices

api_router = APIRouter()
api_router.include_router(health.router, tags=["health"])
api_router.include_router(voices.router, prefix="/voices", tags=["voices"])
api_router.include_router(tts_jobs.router, prefix="/tts/jobs", tags=["tts-jobs"])
api_router.include_router(files.router, prefix="/files", tags=["files"])
