from datetime import datetime

from pydantic import BaseModel, ConfigDict, EmailStr, Field


CLIENT_TYPES = ("comprador", "vendedor", "inquilino", "propietario", "inversionista")
CLIENT_STATUSES = ("prospecto", "activo", "inactivo", "cerrado")
CLIENT_SOURCES = ("web", "referido", "portal", "walk_in", "otro")


class ClientBase(BaseModel):
    first_name: str = Field(min_length=1, max_length=80)
    last_name: str = Field(min_length=1, max_length=80)
    email: EmailStr | None = None
    phone: str = Field(min_length=6, max_length=30)
    client_type: str = Field(pattern="^(comprador|vendedor|inquilino|propietario|inversionista)$")
    status: str = Field(default="prospecto", pattern="^(prospecto|activo|inactivo|cerrado)$")
    source: str = Field(default="otro", pattern="^(web|referido|portal|walk_in|otro)$")
    notes: str | None = None


class ClientCreate(ClientBase):
    pass


class ClientUpdate(BaseModel):
    first_name: str | None = Field(default=None, min_length=1, max_length=80)
    last_name: str | None = Field(default=None, min_length=1, max_length=80)
    email: EmailStr | None = None
    phone: str | None = Field(default=None, min_length=6, max_length=30)
    client_type: str | None = Field(
        default=None, pattern="^(comprador|vendedor|inquilino|propietario|inversionista)$"
    )
    status: str | None = Field(default=None, pattern="^(prospecto|activo|inactivo|cerrado)$")
    source: str | None = Field(default=None, pattern="^(web|referido|portal|walk_in|otro)$")
    notes: str | None = None


class ClientRead(ClientBase):
    model_config = ConfigDict(from_attributes=True)

    id: int
    created_at: datetime
    updated_at: datetime


class ClientListResponse(BaseModel):
    items: list[ClientRead]
    total: int
    page: int
    page_size: int
