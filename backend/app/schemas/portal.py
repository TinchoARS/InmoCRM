from datetime import datetime
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, EmailStr, Field

PortalName = Literal["zonaprop"]
PublicationStatus = Literal["online", "offline", "procesando", "error"]


class PortalMessage(BaseModel):
    type: Literal["error", "warning", "info"]
    code: str | None = None
    text: str


class PortalAccountRead(BaseModel):
    portal: PortalName
    name: str
    # Credenciales del integrador cargadas en el servidor.
    enabled: bool
    environment: Literal["sandbox", "production"]
    configured: bool
    agency_code: str | None = None
    contact_name: str | None = None
    contact_email: str | None = None
    contact_phone: str | None = None
    default_plan: str | None = None
    associated: bool = False
    associated_at: datetime | None = None
    leads_synced_at: datetime | None = None
    last_error: str | None = None
    # Script del botón "Login" de Zonaprop que asocia la inmobiliaria (None si falta el integrador).
    login_script_url: str | None = None
    # Hay secreto para recibir callbacks (consultas al instante).
    callbacks_ready: bool = False


class PortalAccountUpdate(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)

    agency_code: str = Field(min_length=2, max_length=80, pattern=r"^[A-Za-z0-9_.@-]+$")
    contact_name: str = Field(min_length=1, max_length=120)
    contact_email: EmailStr
    contact_phone: str = Field(min_length=6, max_length=30)
    default_plan: str | None = Field(default=None, max_length=60)


class PortalPlan(BaseModel):
    name: str
    # Avisos disponibles del plan; None si Zonaprop no lo informó.
    available: int | None = None


class PortalOption(BaseModel):
    id: str
    name: str


class PortalOptions(BaseModel):
    plans: list[PortalPlan]
    property_types: list[PortalOption]


class PortalLocation(BaseModel):
    id: str
    name: str
    full_name: str | None = None


class PublicationRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    portal: PortalName
    listing_code: str
    status: PublicationStatus
    plan: str
    title: str | None
    property_type_id: str
    location_id: str
    location_name: str | None
    portal_listing_id: str | None
    messages: list[PortalMessage]
    last_error: str | None
    outdated: bool
    published_at: datetime | None
    unpublished_at: datetime | None
    synced_at: datetime | None
    checked_at: datetime | None


class PublicationDraft(BaseModel):
    """Valores para el formulario de publicación (los guardados o los sugeridos)."""

    title: str
    plan: str | None
    property_type_id: str | None
    location_id: str | None
    location_name: str | None


class PropertyPortalStatus(BaseModel):
    portal: PortalName
    name: str
    enabled: bool
    can_manage: bool
    publication: PublicationRead | None
    draft: PublicationDraft
    # Lo que impide publicar.
    problems: list[str]
    # Lo que conviene mejorar pero no impide publicar.
    warnings: list[str]


class PublishRequest(BaseModel):
    """Publicar o actualizar. Lo que no se manda queda como estaba en el aviso (o el sugerido)."""

    model_config = ConfigDict(str_strip_whitespace=True)

    plan: str | None = Field(default=None, min_length=1, max_length=60)
    # Vacío: título automático (tipo, operación, ambientes y ciudad).
    title: str | None = Field(default=None, max_length=80)
    property_type_id: str | None = Field(default=None, min_length=1, max_length=20)
    location_id: str | None = Field(default=None, min_length=1, max_length=40)
    location_name: str | None = Field(default=None, max_length=200)


class LeadSyncResult(BaseModel):
    imported: int


class LeadRef(BaseModel):
    id: int
    name: str


class PortalLeadRead(BaseModel):
    id: int
    portal: PortalName
    contact_type: str
    name: str
    email: str | None
    phone: str | None
    message: str | None
    received_at: datetime
    property: LeadRef | None
    client: LeadRef | None


class CallbackSetupRequest(BaseModel):
    # URL pública (https) del backend que recibe los callbacks.
    url: str = Field(min_length=10, max_length=300, pattern=r"^https://")


class ZonapropCallback(BaseModel):
    """Cuerpo de un callback de Zonaprop (en español). Se aceptan campos extra."""

    model_config = ConfigDict(extra="allow")

    idEvento: str | int | None = None
    tipoEvento: str | None = Field(default=None, max_length=60)
    idMensaje: str | int | None = None
    idContacto: str | int | None = None
    idTipoContacto: str | int | None = None
    idNavplat: str | int | None = None
    referencia: str | None = Field(default=None, max_length=120)
    codigoAviso: str | None = Field(default=None, max_length=120)
    fechaRegistro: str | None = Field(default=None, max_length=60)
    nombre: str | None = Field(default=None, max_length=300)
    email: str | None = Field(default=None, max_length=300)
    telefono: str | None = Field(default=None, max_length=60)
    mensaje: str | None = Field(default=None, max_length=10_000)

    def payload(self) -> dict[str, Any]:
        return self.model_dump(mode="json")
