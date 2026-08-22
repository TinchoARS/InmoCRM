from fastapi import APIRouter

from app.api.routes.auth import router as auth_router
from app.api.routes.clients import router as clients_router
from app.api.routes.dashboard import router as dashboard_router
from app.api.routes.properties import router as properties_router

api_router = APIRouter()
api_router.include_router(auth_router, prefix="/auth", tags=["auth"])
api_router.include_router(clients_router, prefix="/clients", tags=["clients"])
api_router.include_router(properties_router, prefix="/properties", tags=["properties"])
api_router.include_router(dashboard_router, prefix="/dashboard", tags=["dashboard"])
