"""Version 1 REST API routers."""

from fastapi import APIRouter

from pulsehook.api.v1.analytics import router as analytics_router
from pulsehook.api.v1.tasks import router as tasks_router
from pulsehook.api.v1.webhooks import router as webhooks_router

api_v1_router = APIRouter(prefix="/api/v1")
api_v1_router.include_router(tasks_router)
api_v1_router.include_router(webhooks_router)
api_v1_router.include_router(analytics_router)
