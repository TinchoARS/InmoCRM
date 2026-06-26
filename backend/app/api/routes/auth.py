from fastapi import APIRouter, HTTPException, status

from app.core.config import settings
from app.core.security import create_access_token
from app.schemas.auth import LoginRequest, TokenResponse, UserPublic

router = APIRouter()


@router.post("/login", response_model=TokenResponse)
def login(payload: LoginRequest) -> TokenResponse:
    if payload.email != settings.admin_email or payload.password != settings.admin_password:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Credenciales invalidas")

    token = create_access_token(subject=payload.email, role="admin")
    return TokenResponse(access_token=token)


@router.get("/me", response_model=UserPublic)
def me() -> UserPublic:
    return UserPublic(id=1, email=settings.admin_email, name="Administrador", role="admin")
