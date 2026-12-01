"""Esquemas de intereses, visitas, propuestas y actividades.

Las lecturas traen referencias cortas al cliente, la propiedad y los usuarios, para que el
frontend (y el futuro bot) no tenga que pedir cada uno por separado.
"""

from datetime import datetime
from typing import Annotated, Literal

from pydantic import AwareDatetime, BaseModel, ConfigDict, Field, StringConstraints

from app.schemas.property import Currency, OperationType, PropertyStatus

InterestLevel = Literal["alto", "medio", "bajo"]
VisitStatus = Literal["programada", "realizada", "cancelada", "no_asistio"]
ProposalStatus = Literal["pendiente", "contraoferta", "aceptada", "rechazada", "retirada"]
ManualActivityKind = Literal["nota", "llamada", "whatsapp", "email", "reunion"]
AutoActivityKind = Literal[
    "interes_agregado",
    "interes_actualizado",
    "interes_eliminado",
    "visita_programada",
    "visita_actualizada",
    "visita_eliminada",
    "propuesta_creada",
    "propuesta_actualizada",
    "propuesta_eliminada",
    "cliente_compartido",
    "propietario_asignado",
    "propietario_quitado",
    "cliente_creado",
    "cliente_reasignado",
    "cliente_actualizado",
    "cliente_eliminado",
    "propiedad_creada",
    "propiedad_actualizada",
    "propiedad_eliminada",
    "publicacion_portal",
    "consulta_portal",
]
ActivityKind = ManualActivityKind | AutoActivityKind
MANUAL_ACTIVITY_KINDS: tuple[str, ...] = ManualActivityKind.__args__  # type: ignore[attr-defined]

Notes = Annotated[str, StringConstraints(strip_whitespace=True, max_length=2000)]
Text = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=2000)]
Duration = Annotated[int, Field(ge=15, le=480)]
Amount = Annotated[float, Field(gt=0, le=1e12)]


# ---------------------------------------------------------------------------
# Referencias
# ---------------------------------------------------------------------------


class UserRef(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str


class ClientRef(BaseModel):
    id: int
    name: str
    phone: str


class PropertyRef(BaseModel):
    id: int
    address: str
    operation_type: OperationType
    status: PropertyStatus
    price: float | None
    currency: Currency
    # Miniatura de la portada, o null si no tiene fotos.
    cover_thumb: str | None


class _Listing(BaseModel):
    total: int
    page: int
    page_size: int


# ---------------------------------------------------------------------------
# Intereses
# ---------------------------------------------------------------------------


class InterestCreate(BaseModel):
    client_id: int
    property_id: int
    level: InterestLevel = "medio"
    notes: Notes | None = None


class InterestUpdate(BaseModel):
    level: InterestLevel | None = None
    notes: Notes | None = None


class InterestRead(BaseModel):
    id: int
    level: InterestLevel
    notes: str | None
    client: ClientRef
    property: PropertyRef
    created_by: UserRef | None
    created_at: datetime
    updated_at: datetime
    # Si el usuario de la sesión lo puede borrar (editar: cualquiera que vea el cliente).
    can_delete: bool = False


class InterestListResponse(_Listing):
    items: list[InterestRead]


# ---------------------------------------------------------------------------
# Visitas
# ---------------------------------------------------------------------------


class VisitCreate(BaseModel):
    client_id: int
    property_id: int
    # Con zona horaria (ej. "2026-12-01T15:00:00-03:00"). Se guarda en UTC.
    scheduled_at: AwareDatetime
    duration_minutes: Duration = 60
    # Responsable de la visita. Por defecto, quien la agenda.
    assigned_to_id: int | None = None
    notes: Notes | None = None
    # Si el responsable ya tiene otra visita a esa hora la API responde 409; con true se agenda igual.
    allow_overlap: bool = False


class VisitUpdate(BaseModel):
    scheduled_at: AwareDatetime | None = None
    duration_minutes: Duration | None = None
    assigned_to_id: int | None = None
    status: VisitStatus | None = None
    notes: Notes | None = None
    feedback: Notes | None = None
    allow_overlap: bool = False


class VisitRead(BaseModel):
    id: int
    scheduled_at: datetime
    duration_minutes: int
    status: VisitStatus
    notes: str | None
    feedback: str | None
    client: ClientRef
    property: PropertyRef
    assigned_to: UserRef | None
    created_by: UserRef | None
    created_at: datetime
    updated_at: datetime
    # Google Calendar del responsable: si la visita ya está como evento y, si falló, por qué.
    google_synced: bool = False
    google_sync_error: str | None = None
    # Si el usuario de la sesión la puede editar (reprogramar, cerrar, cancelar).
    can_edit: bool = False


class VisitListResponse(_Listing):
    items: list[VisitRead]


class VisitConflict(BaseModel):
    """Cuerpo del 409 por choque de horarios."""

    detail: str
    conflicts: list[VisitRead]


# ---------------------------------------------------------------------------
# Propuestas
# ---------------------------------------------------------------------------


class ProposalCreate(BaseModel):
    client_id: int
    property_id: int
    amount: Amount
    currency: Currency = "USD"
    notes: Notes | None = None


class ProposalUpdate(BaseModel):
    amount: Amount | None = None
    currency: Currency | None = None
    status: ProposalStatus | None = None
    notes: Notes | None = None


class ProposalRead(BaseModel):
    id: int
    amount: float
    currency: Currency
    status: ProposalStatus
    notes: str | None
    client: ClientRef
    property: PropertyRef
    created_by: UserRef | None
    created_at: datetime
    updated_at: datetime
    # Si el usuario de la sesión la puede editar.
    can_edit: bool = False


class ProposalListResponse(_Listing):
    items: list[ProposalRead]


# ---------------------------------------------------------------------------
# Actividades
# ---------------------------------------------------------------------------


class ActivityCreate(BaseModel):
    """Actividad manual. Tiene que estar asociada a un cliente, a una propiedad o a ambos."""

    kind: ManualActivityKind
    description: Text
    client_id: int | None = None
    property_id: int | None = None
    # Por defecto, ahora.
    occurred_at: AwareDatetime | None = None


class ActivityRead(BaseModel):
    id: int
    kind: ActivityKind
    description: str
    # true en las cargadas por un usuario (nota, llamada...): solo esas se pueden borrar.
    is_manual: bool
    client: ClientRef | None
    property: PropertyRef | None
    user: UserRef | None
    occurred_at: datetime
    created_at: datetime


class ActivityListResponse(_Listing):
    items: list[ActivityRead]
