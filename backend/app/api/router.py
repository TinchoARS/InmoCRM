from fastapi import APIRouter, Depends

from app.api.deps import get_current_user
from app.api.routes.auth import router as auth_router
from app.api.routes.clients import router as clients_router
from app.api.routes.dashboard import router as dashboard_router
from app.api.routes.properties import router as properties_router
from app.api.routes.users import router as users_router

# Todo lo que no sea /auth exige un usuario autenticado y activo.
protected = [Depends(get_current_user)]

api_router = APIRouter()
api_router.include_router(auth_router, prefix="/auth", tags=["auth"])
api_router.include_router(users_router, prefix="/users", tags=["users"], dependencies=protected)
api_router.include_router(clients_router, prefix="/clients", tags=["clients"], dependencies=protected)
api_router.include_router(properties_router, prefix="/properties", tags=["properties"], dependencies=protected)
api_router.include_router(dashboard_router, prefix="/dashboard", tags=["dashboard"], dependencies=protected)
