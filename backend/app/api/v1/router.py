"""Root router aggregating all /api/v1 endpoints."""

from __future__ import annotations

from fastapi import APIRouter, Depends

from app.api.deps import limit_api
from app.api.v1 import admin, auth, coding, dashboard, health, interviews, jobs, rag, resumes, roadmaps, skills, users

api_router = APIRouter(dependencies=[Depends(limit_api)])
api_router.include_router(health.router)
api_router.include_router(auth.router)
api_router.include_router(users.router)
api_router.include_router(resumes.router)
api_router.include_router(skills.router)
api_router.include_router(roadmaps.router)
api_router.include_router(interviews.router)
api_router.include_router(coding.router)
api_router.include_router(jobs.router)
api_router.include_router(dashboard.router)
api_router.include_router(rag.router)
api_router.include_router(admin.router)
