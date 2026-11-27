from datetime import datetime
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, EmailStr, Field, StringConstraints, field_validator

from app.core.security import MAX_PASSWORD_BYTES

UserRole = Literal["admin", "empleado"]
# Se recorta antes de validar: un nombre de solo espacios es inválido.
UserName = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=120)]


def _check_password_bytes(value: str) -> str:
    if len(value.encode("utf-8")) > MAX_PASSWORD_BYTES:
        raise ValueError("La contraseña es demasiado larga")
    return value


class LoginRequest(BaseModel):
    email: EmailStr
    password: str = Field(min_length=1, max_length=128)


class UserPublic(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    email: EmailStr
    name: str
    role: UserRole


class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    expires_at: datetime
    user: UserPublic


class UserRead(UserPublic):
    is_active: bool
    created_at: datetime


class UserCreate(BaseModel):
    email: EmailStr
    name: UserName
    password: str = Field(min_length=8, max_length=128)
    role: UserRole = "empleado"

    _password_bytes = field_validator("password")(_check_password_bytes)


class UserUpdate(BaseModel):
    email: EmailStr | None = None
    name: UserName | None = None
    role: UserRole | None = None
    is_active: bool | None = None
    password: str | None = Field(default=None, min_length=8, max_length=128)

    _password_bytes = field_validator("password")(
        lambda value: value if value is None else _check_password_bytes(value)
    )
