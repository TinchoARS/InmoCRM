from datetime import datetime
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, EmailStr, Field, StringConstraints

from app.schemas.crm import UserRef

ClientType = Literal["comprador", "inquilino", "propietario"]
ClientStatus = Literal["prospecto", "activo", "inactivo", "cerrado"]
ClientSource = Literal["web", "zonaprop", "facebook", "whatsapp", "referido"]

CLIENT_TYPES: tuple[str, ...] = ClientType.__args__  # type: ignore[attr-defined]
CLIENT_STATUSES: tuple[str, ...] = ClientStatus.__args__  # type: ignore[attr-defined]
CLIENT_SOURCES: tuple[str, ...] = ClientSource.__args__  # type: ignore[attr-defined]

# Obligatorios: nombre y teléfono (sin espacios sueltos).
FirstName = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=80)]
LastName = Annotated[str, StringConstraints(strip_whitespace=True, max_length=80)]
Phone = Annotated[str, StringConstraints(strip_whitespace=True, min_length=6, max_length=30)]
# Propiedades existentes de las que es dueño (solo propietarios). Lista completa.
PropertyIds = Annotated[list[int], Field(max_length=100)]


class OwnedProperty(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    address: str
    operation_type: str
    status: str


class ClientBase(BaseModel):
    first_name: FirstName
    last_name: LastName = ""
    email: EmailStr | None = None
    phone: Phone
    client_type: ClientType = "comprador"
    status: ClientStatus = "prospecto"
    source: ClientSource = "web"
    notes: str | None = None


class ClientCreate(ClientBase):
    property_ids: PropertyIds = []


class ClientUpdate(BaseModel):
    first_name: FirstName | None = None
    last_name: LastName | None = None
    email: EmailStr | None = None
    phone: Phone | None = None
    client_type: ClientType | None = None
    status: ClientStatus | None = None
    source: ClientSource | None = None
    notes: str | None = None
    # Si viene, reemplaza la lista de propiedades del propietario ([] las desvincula).
    property_ids: PropertyIds | None = None
    # Nuevo dueño del cliente. Solo admin (si no: 403).
    owner_id: int | None = None


class ClientRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    first_name: str
    last_name: str
    email: str | None
    phone: str
    client_type: ClientType
    status: ClientStatus
    source: ClientSource
    notes: str | None
    # Quien lo cargó (null si ese usuario se borró) y los compañeros con los que lo compartió.
    owner: UserRef | None
    shared_with: list[UserRef]
    # Propiedades de las que es dueño ([] si no es propietario).
    owned_properties: list[OwnedProperty]
    created_at: datetime
    updated_at: datetime


class ClientListResponse(BaseModel):
    items: list[ClientRead]
    total: int
    page: int
    page_size: int


class ClientSharesUpdate(BaseModel):
    """Lista completa de compañeros con los que se comparte (reemplaza la anterior; [] deja de compartir)."""

    user_ids: list[int] = Field(max_length=50)
