from fastapi import APIRouter, Depends

from app.api.deps import get_current_user
from app.api.routes.activities import router as activities_router
from app.api.routes.assistant import router as assistant_router
from app.api.routes.auth import router as auth_router
from app.api.routes.clients import router as clients_router
from app.api.routes.dashboard import router as dashboard_router
from app.api.routes.google_calendar import router as google_calendar_router
from app.api.routes.interests import router as interests_router
from app.api.routes.properties import router as properties_router
from app.api.routes.proposals import router as proposals_router
from app.api.routes.user_options import router as user_options_router
from app.api.routes.users import router as users_router
from app.api.routes.visits import router as visits_router

# Todo lo que no sea /auth exige un usuario autenticado y activo.
protected = [Depends(get_current_user)]

api_router = APIRouter()
api_router.include_router(auth_router, prefix="/auth", tags=["auth"])
# Antes que el router de usuarios (solo admin): /users/options lo usa cualquier usuario.
api_router.include_router(user_options_router, prefix="/users", tags=["users"], dependencies=protected)
api_router.include_router(users_router, prefix="/users", tags=["users"], dependencies=protected)
api_router.include_router(clients_router, prefix="/clients", tags=["clients"], dependencies=protected)
api_router.include_router(properties_router, prefix="/properties", tags=["properties"], dependencies=protected)
api_router.include_router(interests_router, prefix="/interests", tags=["interests"], dependencies=protected)
api_router.include_router(visits_router, prefix="/visits", tags=["visits"], dependencies=protected)
api_router.include_router(proposals_router, prefix="/proposals", tags=["proposals"], dependencies=protected)
api_router.include_router(activities_router, prefix="/activities", tags=["activities"], dependencies=protected)
api_router.include_router(dashboard_router, prefix="/dashboard", tags=["dashboard"], dependencies=protected)
api_router.include_router(
    google_calendar_router, prefix="/google-calendar", tags=["google-calendar"], dependencies=protected
)
api_router.include_router(assistant_router, prefix="/assistant", tags=["assistant"], dependencies=protected)
