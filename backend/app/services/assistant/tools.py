"""Herramientas del asistente.

El asistente actúa como el usuario que chatea: cada herramienta llama a la misma función que el
endpoint correspondiente, con ese usuario, así que valen las mismas reglas de visibilidad,
permisos y validación, y los cambios quedan en el historial como cualquier otro.

- Consultas (`READ_TOOLS`): se ejecutan en el momento y devuelven datos compactos.
- Cambios (`WRITE_TOOLS`): no se ejecutan. Se validan, se arma un resumen en español y quedan
  como acción pendiente hasta que el usuario la confirma (`execute_action`).
"""

from __future__ import annotations

import json
from collections.abc import Callable
from dataclasses import dataclass
from datetime import date, datetime, time, timedelta
from typing import Any, Literal

from fastapi import HTTPException
from fastapi.responses import JSONResponse
from pydantic import BaseModel, ConfigDict, Field, ValidationError
from sqlalchemy.orm import Session

from app.api.routes import activities as activity_routes
from app.api.routes import clients as client_routes
from app.api.routes import dashboard as dashboard_routes
from app.api.routes import interests as interest_routes
from app.api.routes import properties as property_routes
from app.api.routes import proposals as proposal_routes
from app.api.routes import user_options as user_option_routes
from app.api.routes import visits as visit_routes
from app.models.crm import Proposal, Visit
from app.models.user import User
from app.schemas.client import ClientCreate, ClientSource, ClientStatus, ClientType, ClientUpdate
from app.schemas.crm import (
    ActivityCreate,
    InterestCreate,
    InterestLevel,
    ManualActivityKind,
    ProposalCreate,
    ProposalStatus,
    ProposalUpdate,
    VisitCreate,
    VisitStatus,
    VisitUpdate,
)
from app.schemas.property import Currency, OperationType, PropertyCreate, PropertyStatus, PropertyType, PropertyUpdate
from app.services.client_access import get_visible_client_or_404
from app.services.crm import (
    LOCAL_TZ,
    check_visible,
    client_name,
    get_active_user_or_422,
    get_client_or_422,
    get_property_or_422,
    local_text,
    money_text,
    not_found,
)
from app.services.google_calendar import GoogleApi
from app.services.permissions import can_edit_proposal, can_edit_visit
from app.services.storage import Storage

MAX_RESULT_CHARS = 12_000
# Si un listado no entra, se acortan las notas y descripciones antes de cortar registros.
LONG_TEXT_CHARS = 300
# Campos que no le sirven al modelo y gastan tokens.
_DROPPED_KEYS = {"images", "cover_thumb", "cover", "urls", "updated_at", "google_synced", "google_sync_error"}


# Nombres de campos para los resúmenes y errores que lee el usuario.
FIELD_LABELS = {
    "first_name": "nombre",
    "last_name": "apellido",
    "phone": "teléfono",
    "email": "email",
    "client_type": "tipo",
    "status": "estado",
    "source": "origen",
    "notes": "notas",
    "address": "dirección",
    "city": "ciudad",
    "operation_type": "operación",
    "property_type": "tipo de propiedad",
    "price": "precio",
    "currency": "moneda",
    "bedrooms": "dormitorios",
    "bathrooms": "baños",
    "area_m2": "superficie (m²)",
    "description": "descripción",
    "scheduled_at": "fecha y hora",
    "duration_minutes": "duración (min)",
    "assigned_to_id": "responsable",
    "feedback": "devolución",
    "amount": "monto",
    "level": "interés",
    "client_id": "cliente",
    "property_id": "propiedad",
    "kind": "tipo",
}


class ToolError(Exception):
    """Error para devolverle al modelo (y, al confirmar, al usuario)."""


@dataclass
class ToolContext:
    db: Session
    user: User
    storage: Storage
    google: GoogleApi


# ---------------------------------------------------------------------------
# Utilidades
# ---------------------------------------------------------------------------


class _Args(BaseModel):
    model_config = ConfigDict(extra="forbid")


def _local(value: datetime) -> str:
    if value.tzinfo is None:
        value = value.replace(tzinfo=LOCAL_TZ)
    return value.astimezone(LOCAL_TZ).isoformat(timespec="minutes")


def _prune(value: Any) -> Any:
    if isinstance(value, dict):
        return {key: _prune(item) for key, item in value.items() if key not in _DROPPED_KEYS}
    if isinstance(value, list):
        return [_prune(item) for item in value]
    if isinstance(value, datetime):
        return _local(value)
    if isinstance(value, date):
        return value.isoformat()
    return value


def to_json(value: Any) -> str:
    """Resultado compacto para el modelo: sin fotos ni metadatos, fechas en hora de Argentina."""
    if isinstance(value, BaseModel):
        value = value.model_dump(mode="python")
    elif isinstance(value, list):
        value = [item.model_dump(mode="python") if isinstance(item, BaseModel) else item for item in value]
    pruned = _prune(value)
    text = json.dumps(pruned, ensure_ascii=False, default=str)
    if len(text) <= MAX_RESULT_CHARS:
        return text
    text = json.dumps(_shorten(pruned), ensure_ascii=False, default=str)
    if len(text) <= MAX_RESULT_CHARS:
        return text + " (se acortaron textos largos: pedí el detalle del registro para verlos completos)"
    return text[:MAX_RESULT_CHARS] + "… (resultado recortado: filtrá más la búsqueda)"


def _shorten(value: Any) -> Any:
    if isinstance(value, dict):
        return {key: _shorten(item) for key, item in value.items()}
    if isinstance(value, list):
        return [_shorten(item) for item in value]
    if isinstance(value, str) and len(value) > LONG_TEXT_CHARS:
        return value[:LONG_TEXT_CHARS] + "…"
    return value


def error_text(detail: Any) -> str:
    """Texto legible de un HTTPException o un error de validación."""
    if isinstance(detail, str):
        return detail
    if isinstance(detail, list):
        parts = []
        for item in detail:
            if isinstance(item, dict):
                loc = [str(part) for part in item.get("loc", []) if part not in ("body", "query")]
                field = FIELD_LABELS.get(loc[-1], loc[-1]) if loc else ""
                parts.append(f"{field}: {item.get('msg', '')}" if field else str(item.get("msg", "")))
            else:
                parts.append(str(item))
        return "; ".join(parts)
    return str(detail)


def parse_datetime(value: str) -> datetime:
    """ISO 8601; sin zona se toma como hora de Argentina."""
    try:
        parsed = datetime.fromisoformat(value.strip())
    except ValueError as error:
        raise ToolError(f"Fecha inválida: {value!r}. Usá formato ISO, por ejemplo 2026-12-03T16:00.") from error
    return parsed if parsed.tzinfo else parsed.replace(tzinfo=LOCAL_TZ)


def _day_range(day_from: str | None, day_to: str | None) -> tuple[datetime | None, datetime | None]:
    """Días locales (AAAA-MM-DD) a un rango [desde, hasta) con zona."""

    def start(value: str) -> datetime:
        try:
            return datetime.combine(date.fromisoformat(value), time(0), LOCAL_TZ)
        except ValueError as error:
            raise ToolError(f"Fecha inválida: {value!r}. Usá AAAA-MM-DD.") from error

    begin = start(day_from) if day_from else None
    end = start(day_to) + timedelta(days=1) if day_to else None
    return begin, end


def _changes_text(changes: dict[str, Any]) -> str:
    parts = []
    for key, value in changes.items():
        label = FIELD_LABELS.get(key, key)
        if isinstance(value, datetime):
            value = local_text(value)
        parts.append(f"{label}: {value if value not in (None, '') else '(vacío)'}")
    return ", ".join(parts)


# ---------------------------------------------------------------------------
# Consultas
# ---------------------------------------------------------------------------


class SearchClientsArgs(_Args):
    q: str | None = Field(default=None, description="Texto a buscar en nombre, email o teléfono")
    status: ClientStatus | None = None
    client_type: ClientType | None = None
    page: int = Field(default=1, ge=1)


def _search_clients(ctx: ToolContext, args: SearchClientsArgs) -> Any:
    return client_routes.list_clients(
        db=ctx.db,
        current_user=ctx.user,
        q=args.q,
        status=args.status,
        client_type=args.client_type,
        source=None,
        scope="all" if ctx.user.role == "admin" else "mine",
        page=args.page,
        page_size=10,
    )


class ClientIdArgs(_Args):
    client_id: int


def _get_client(ctx: ToolContext, args: ClientIdArgs) -> Any:
    return client_routes.get_client(client_id=args.client_id, db=ctx.db, current_user=ctx.user)


class SearchPropertiesArgs(_Args):
    q: str | None = Field(default=None, description="Texto a buscar en dirección, ciudad o descripción")
    status: PropertyStatus | None = None
    operation_type: OperationType | None = None
    property_type: PropertyType | None = None
    bedrooms_min: int | None = Field(default=None, ge=0)
    area_min: float | None = Field(default=None, ge=0, description="Superficie mínima en m²")
    area_max: float | None = Field(default=None, ge=0, description="Superficie máxima en m²")
    page: int = Field(default=1, ge=1)


def _search_properties(ctx: ToolContext, args: SearchPropertiesArgs) -> Any:
    return property_routes.list_properties(
        db=ctx.db,
        storage=ctx.storage,
        q=args.q,
        status_value=args.status,
        operation_type=args.operation_type,
        property_type=args.property_type,
        bedrooms_min=args.bedrooms_min,
        bathrooms_min=None,
        area_min=args.area_min,
        area_max=args.area_max,
        created_by=None,
        page=args.page,
        page_size=10,
        current_user=ctx.user,
    )


class PropertyIdArgs(_Args):
    property_id: int


def _get_property(ctx: ToolContext, args: PropertyIdArgs) -> Any:
    return property_routes.get_property(
        property_id=args.property_id, db=ctx.db, storage=ctx.storage, current_user=ctx.user
    )


class ListVisitsArgs(_Args):
    day_from: str | None = Field(default=None, description="Primer día (AAAA-MM-DD, incluido)")
    day_to: str | None = Field(default=None, description="Último día (AAAA-MM-DD, incluido)")
    assigned_to: int | None = Field(default=None, description="Id del responsable; omitir para todas las que veo")
    client_id: int | None = None
    property_id: int | None = None
    status: VisitStatus | None = None
    page: int = Field(default=1, ge=1)


def _list_visits(ctx: ToolContext, args: ListVisitsArgs) -> Any:
    begin, end = _day_range(args.day_from, args.day_to)
    return visit_routes.list_visits(
        client_id=args.client_id,
        property_id=args.property_id,
        assigned_to=args.assigned_to,
        status_filter=args.status,
        date_from=begin,
        date_to=end,
        order="asc",
        page=args.page,
        page_size=20,
        db=ctx.db,
        storage=ctx.storage,
        current_user=ctx.user,
    )


class ListByClientPropertyArgs(_Args):
    client_id: int | None = None
    property_id: int | None = None
    page: int = Field(default=1, ge=1)


class ListProposalsArgs(ListByClientPropertyArgs):
    status: ProposalStatus | None = None


def _list_proposals(ctx: ToolContext, args: ListProposalsArgs) -> Any:
    return proposal_routes.list_proposals(
        client_id=args.client_id,
        property_id=args.property_id,
        status_filter=args.status,
        page=args.page,
        page_size=20,
        db=ctx.db,
        storage=ctx.storage,
        current_user=ctx.user,
    )


def _list_interests(ctx: ToolContext, args: ListByClientPropertyArgs) -> Any:
    return interest_routes.list_interests(
        client_id=args.client_id,
        property_id=args.property_id,
        page=args.page,
        page_size=20,
        db=ctx.db,
        storage=ctx.storage,
        current_user=ctx.user,
    )


class ListActivitiesArgs(ListByClientPropertyArgs):
    day_from: str | None = Field(default=None, description="Primer día (AAAA-MM-DD, incluido)")
    day_to: str | None = Field(default=None, description="Último día (AAAA-MM-DD, incluido)")


def _list_activities(ctx: ToolContext, args: ListActivitiesArgs) -> Any:
    begin, end = _day_range(args.day_from, args.day_to)
    return activity_routes.list_activities(
        client_id=args.client_id,
        property_id=args.property_id,
        user_id=None,
        kind=None,
        date_from=begin,
        date_to=end,
        page=args.page,
        page_size=20,
        db=ctx.db,
        storage=ctx.storage,
        current_user=ctx.user,
    )


class NoArgs(_Args):
    pass


def _list_users(ctx: ToolContext, _args: NoArgs) -> Any:
    return user_option_routes.user_options(db=ctx.db)


def _dashboard(ctx: ToolContext, _args: NoArgs) -> Any:
    return dashboard_routes.dashboard(db=ctx.db, storage=ctx.storage, current_user=ctx.user)


# ---------------------------------------------------------------------------
# Cambios (quedan pendientes de confirmación)
# ---------------------------------------------------------------------------


class CreateClientArgs(_Args):
    first_name: str
    last_name: str = ""
    phone: str
    email: str | None = None
    client_type: ClientType = "comprador"
    status: ClientStatus = "prospecto"
    source: ClientSource = "web"
    notes: str | None = None


class UpdateClientArgs(_Args):
    client_id: int
    first_name: str | None = None
    last_name: str | None = None
    phone: str | None = None
    email: str | None = None
    client_type: ClientType | None = None
    status: ClientStatus | None = None
    source: ClientSource | None = None
    notes: str | None = None


class CreatePropertyArgs(_Args):
    address: str
    city: str = "Buenos Aires"
    operation_type: OperationType
    property_type: PropertyType
    status: PropertyStatus = "disponible"
    price: float | None = Field(default=None, ge=0)
    currency: Currency = "USD"
    bedrooms: int | None = Field(default=None, ge=0)
    bathrooms: int | None = Field(default=None, ge=0)
    area_m2: float | None = Field(default=None, ge=0)
    description: str | None = None


class UpdatePropertyArgs(_Args):
    property_id: int
    address: str | None = None
    city: str | None = None
    operation_type: OperationType | None = None
    property_type: PropertyType | None = None
    status: PropertyStatus | None = None
    price: float | None = Field(default=None, ge=0)
    currency: Currency | None = None
    bedrooms: int | None = Field(default=None, ge=0)
    bathrooms: int | None = Field(default=None, ge=0)
    area_m2: float | None = Field(default=None, ge=0)
    description: str | None = None


class ScheduleVisitArgs(_Args):
    client_id: int
    property_id: int
    scheduled_at: str = Field(description="Fecha y hora local, ISO: 2026-12-03T16:00")
    duration_minutes: int = Field(default=60, ge=15, le=480)
    assigned_to_id: int | None = Field(default=None, description="Responsable; omitir = el usuario que chatea")
    notes: str | None = None
    allow_overlap: bool = Field(default=False, description="Solo si el usuario pidió agendarla igual")


class UpdateVisitArgs(_Args):
    visit_id: int
    scheduled_at: str | None = Field(default=None, description="Nueva fecha y hora local, ISO")
    duration_minutes: int | None = Field(default=None, ge=15, le=480)
    assigned_to_id: int | None = None
    status: VisitStatus | None = None
    notes: str | None = None
    feedback: str | None = Field(default=None, description="Devolución del cliente después de la visita")
    allow_overlap: bool = False


class CreateProposalArgs(_Args):
    client_id: int
    property_id: int
    amount: float = Field(gt=0)
    currency: Currency = "USD"
    notes: str | None = None


class UpdateProposalArgs(_Args):
    proposal_id: int
    amount: float | None = Field(default=None, gt=0)
    currency: Currency | None = None
    status: ProposalStatus | None = None
    notes: str | None = None


class AddInterestArgs(_Args):
    client_id: int
    property_id: int
    level: InterestLevel = "medio"
    notes: str | None = None


class LogActivityArgs(_Args):
    kind: ManualActivityKind = Field(description="nota, llamada, whatsapp, email o reunion")
    description: str
    client_id: int | None = None
    property_id: int | None = None


def _fields(args: BaseModel, *, exclude: set[str]) -> dict[str, Any]:
    return {key: value for key, value in args.model_dump(exclude_unset=True).items() if key not in exclude}


def _require_changes(changes: dict[str, Any]) -> None:
    if not changes:
        raise ToolError("No indicaste ningún cambio.")


# Datos que se pueden vaciar con null; en el resto el endpoint ignora el null o lo rechaza.
_CLEARABLE = {
    "client": {"email", "notes"},
    "property": {"price", "bedrooms", "bathrooms", "area_m2", "description"},
    "proposal": {"notes"},
}


def _update_changes(args: BaseModel, *, exclude: set[str], kind: str) -> dict[str, Any]:
    changes = {
        key: value
        for key, value in _fields(args, exclude=exclude).items()
        if value is not None or key in _CLEARABLE[kind]
    }
    _require_changes(changes)
    return changes


def _details(payload: BaseModel, *, shown: set[str]) -> str:
    """El resto de los datos que se van a guardar, para que el usuario los vea antes de confirmar."""
    extra = {
        key: value
        for key, value in payload.model_dump().items()
        if key not in shown and value not in (None, "", [])
    }
    return f" Además: {_changes_text(extra)}." if extra else ""


# Resúmenes: validan con el mismo esquema que el endpoint y describen el cambio en español.


def _summary_create_client(ctx: ToolContext, args: CreateClientArgs) -> str:
    payload = ClientCreate(**args.model_dump())
    name = f"{payload.first_name} {payload.last_name}".strip()
    shown = {"first_name", "last_name", "phone", "client_type", "status"}
    return f"Crear el cliente {name} (tel. {payload.phone}, {payload.client_type}, {payload.status}).{_details(payload, shown=shown)}"


def _summary_update_client(ctx: ToolContext, args: UpdateClientArgs) -> str:
    changes = _update_changes(args, exclude={"client_id"}, kind="client")
    ClientUpdate(**changes)
    client = get_visible_client_or_404(ctx.db, args.client_id, ctx.user)
    return f"Actualizar al cliente {client_name(client)}: {_changes_text(changes)}."


def _summary_create_property(ctx: ToolContext, args: CreatePropertyArgs) -> str:
    payload = PropertyCreate(**args.model_dump())
    price = f", {money_text(payload.price, payload.currency)}" if payload.price else ""
    shown = {"address", "city", "property_type", "operation_type", "price", "currency"}
    return (
        f"Cargar la propiedad {payload.address} ({payload.city}): {payload.property_type} "
        f"en {payload.operation_type}{price}.{_details(payload, shown=shown)}"
    )


def _summary_update_property(ctx: ToolContext, args: UpdatePropertyArgs) -> str:
    changes = _update_changes(args, exclude={"property_id"}, kind="property")
    PropertyUpdate(**changes)
    item = property_routes._editable_property_or_404(ctx.db, args.property_id, ctx.user)
    return f"Actualizar la propiedad {item.address}: {_changes_text(changes)}."


def _visit_create_payload(args: ScheduleVisitArgs) -> VisitCreate:
    data = args.model_dump()
    data["scheduled_at"] = parse_datetime(args.scheduled_at)
    return VisitCreate(**data)


def _summary_schedule_visit(ctx: ToolContext, args: ScheduleVisitArgs) -> str:
    payload = _visit_create_payload(args)
    client = get_client_or_422(ctx.db, payload.client_id, ctx.user)
    item = get_property_or_422(ctx.db, payload.property_id)
    assignee = get_active_user_or_422(ctx.db, payload.assigned_to_id) if payload.assigned_to_id else ctx.user
    return (
        f"Agendar una visita de {client_name(client)} a {item.address} el {local_text(payload.scheduled_at)} "
        f"({payload.duration_minutes} min), responsable: {assignee.name}{_OVERLAP_NOTE if args.allow_overlap else ''}."
        f"{_details(payload, shown={'client_id', 'property_id', 'scheduled_at', 'duration_minutes', 'assigned_to_id', 'allow_overlap'})}"
    )


# Se avisa en la confirmación: sin esto, el usuario no ve que se saltea el control de superposición.
_OVERLAP_NOTE = " (aunque se superponga con otra visita del responsable)"


def _visible_visit(ctx: ToolContext, visit_id: int) -> Visit:
    visit = ctx.db.get(Visit, visit_id)
    if visit is None:
        raise not_found("Visita no encontrada")
    check_visible(visit.client, ctx.user, "Visita no encontrada", assigned_to_id=visit.assigned_to_id)
    if not can_edit_visit(visit, ctx.user):
        raise ToolError("No podés modificar esta visita: solo su responsable, quien la cargó o un administrador.")
    return visit


def _visit_update_payload(args: UpdateVisitArgs) -> tuple[VisitUpdate, dict[str, Any]]:
    changes = _fields(args, exclude={"visit_id", "allow_overlap"})
    # Un null en un dato obligatorio significa "sin cambios" (como en el endpoint de visitas).
    for key in ("scheduled_at", "duration_minutes", "status", "assigned_to_id"):
        if changes.get(key, 0) is None:
            changes.pop(key)
    _require_changes(changes)
    if "scheduled_at" in changes:
        changes["scheduled_at"] = parse_datetime(changes["scheduled_at"])
    return VisitUpdate(**changes, allow_overlap=args.allow_overlap), changes


def _summary_update_visit(ctx: ToolContext, args: UpdateVisitArgs) -> str:
    _, changes = _visit_update_payload(args)
    visit = _visible_visit(ctx, args.visit_id)
    return (
        f"Actualizar la visita de {client_name(visit.client)} a {visit.property.address} "
        f"del {local_text(visit.scheduled_at)}: {_changes_text(changes)}"
        f"{_OVERLAP_NOTE if args.allow_overlap else ''}."
    )


def _summary_create_proposal(ctx: ToolContext, args: CreateProposalArgs) -> str:
    payload = ProposalCreate(**args.model_dump())
    client = get_client_or_422(ctx.db, payload.client_id, ctx.user)
    item = get_property_or_422(ctx.db, payload.property_id)
    shown = {"client_id", "property_id", "amount", "currency"}
    return (
        f"Registrar una propuesta de {client_name(client)} por {item.address}: "
        f"{money_text(payload.amount, payload.currency)}.{_details(payload, shown=shown)}"
    )


def _visible_proposal(ctx: ToolContext, proposal_id: int) -> Proposal:
    proposal = ctx.db.get(Proposal, proposal_id)
    if proposal is None:
        raise not_found("Propuesta no encontrada")
    check_visible(proposal.client, ctx.user, "Propuesta no encontrada")
    if not can_edit_proposal(proposal, ctx.user):
        raise ToolError("No podés modificar esta propuesta: solo quien la cargó, el dueño del cliente o un administrador.")
    return proposal


def _summary_update_proposal(ctx: ToolContext, args: UpdateProposalArgs) -> str:
    changes = _update_changes(args, exclude={"proposal_id"}, kind="proposal")
    ProposalUpdate(**changes)
    proposal = _visible_proposal(ctx, args.proposal_id)
    return (
        f"Actualizar la propuesta de {client_name(proposal.client)} por {proposal.property.address}: "
        f"{_changes_text(changes)}."
    )


def _summary_add_interest(ctx: ToolContext, args: AddInterestArgs) -> str:
    payload = InterestCreate(**args.model_dump())
    client = get_client_or_422(ctx.db, payload.client_id, ctx.user)
    item = get_property_or_422(ctx.db, payload.property_id)
    shown = {"client_id", "property_id", "level"}
    return f"Registrar interés {payload.level} de {client_name(client)} en {item.address}.{_details(payload, shown=shown)}"


def _summary_log_activity(ctx: ToolContext, args: LogActivityArgs) -> str:
    payload = ActivityCreate(**args.model_dump())
    if payload.client_id is None and payload.property_id is None:
        raise ToolError("Indicá el cliente o la propiedad a la que corresponde.")
    target = []
    if payload.client_id is not None:
        target.append(client_name(get_client_or_422(ctx.db, payload.client_id, ctx.user)))
    if payload.property_id is not None:
        target.append(get_property_or_422(ctx.db, payload.property_id).address)
    return f"Anotar en el historial ({payload.kind}) de {' / '.join(target)}: «{payload.description}»."


# Ejecución al confirmar: devuelve (texto del resultado, tipo de registro, id).
Outcome = tuple[str, str | None, int | None]


def _visit_outcome(result: Any, verb: str) -> Outcome:
    if isinstance(result, JSONResponse):
        body = json.loads(bytes(result.body))
        raise ToolError(
            f"{body.get('detail', 'Se superpone con otra visita')}. Si querés agendarla igual, pedímelo de nuevo."
        )
    # La agenda muestra solo las visitas propias y próximas; el detalle del cliente, todas.
    return (
        f"Visita {verb}: {result.client.name} a {result.property.address}, {local_text(result.scheduled_at)}.",
        "client",
        result.client.id,
    )


def _run_create_client(ctx: ToolContext, args: CreateClientArgs) -> Outcome:
    client = client_routes.create_client(payload=ClientCreate(**args.model_dump()), db=ctx.db, current_user=ctx.user)
    return f"Cliente creado: {client.first_name} {client.last_name}".strip() + ".", "client", client.id


def _run_update_client(ctx: ToolContext, args: UpdateClientArgs) -> Outcome:
    payload = ClientUpdate(**_update_changes(args, exclude={"client_id"}, kind="client"))
    client = client_routes.update_client(client_id=args.client_id, payload=payload, db=ctx.db, current_user=ctx.user)
    return f"Cliente actualizado: {client.first_name} {client.last_name}".strip() + ".", "client", client.id


def _run_create_property(ctx: ToolContext, args: CreatePropertyArgs) -> Outcome:
    item = property_routes.create_property(
        payload=PropertyCreate(**args.model_dump()), db=ctx.db, storage=ctx.storage, current_user=ctx.user
    )
    return f"Propiedad cargada: {item.address}.", "property", item.id


def _run_update_property(ctx: ToolContext, args: UpdatePropertyArgs) -> Outcome:
    payload = PropertyUpdate(**_update_changes(args, exclude={"property_id"}, kind="property"))
    item = property_routes.update_property(
        property_id=args.property_id, payload=payload, db=ctx.db, storage=ctx.storage, current_user=ctx.user
    )
    return f"Propiedad actualizada: {item.address}.", "property", item.id


def _run_schedule_visit(ctx: ToolContext, args: ScheduleVisitArgs) -> Outcome:
    result = visit_routes.create_visit(
        payload=_visit_create_payload(args), db=ctx.db, storage=ctx.storage, google=ctx.google, current_user=ctx.user
    )
    return _visit_outcome(result, "agendada")


def _run_update_visit(ctx: ToolContext, args: UpdateVisitArgs) -> Outcome:
    payload, _ = _visit_update_payload(args)
    result = visit_routes.update_visit(
        visit_id=args.visit_id, payload=payload, db=ctx.db, storage=ctx.storage, google=ctx.google, current_user=ctx.user
    )
    return _visit_outcome(result, "actualizada")


def _run_create_proposal(ctx: ToolContext, args: CreateProposalArgs) -> Outcome:
    proposal = proposal_routes.create_proposal(
        payload=ProposalCreate(**args.model_dump()), db=ctx.db, storage=ctx.storage, current_user=ctx.user
    )
    return (
        f"Propuesta registrada: {proposal.client.name} por {proposal.property.address}, "
        f"{money_text(proposal.amount, proposal.currency)}.",
        "client",
        proposal.client.id,
    )


def _run_update_proposal(ctx: ToolContext, args: UpdateProposalArgs) -> Outcome:
    payload = ProposalUpdate(**_update_changes(args, exclude={"proposal_id"}, kind="proposal"))
    proposal = proposal_routes.update_proposal(
        proposal_id=args.proposal_id, payload=payload, db=ctx.db, storage=ctx.storage, current_user=ctx.user
    )
    return (
        f"Propuesta actualizada: {proposal.client.name} por {proposal.property.address} ({proposal.status}).",
        "client",
        proposal.client.id,
    )


def _run_add_interest(ctx: ToolContext, args: AddInterestArgs) -> Outcome:
    interest = interest_routes.create_interest(
        payload=InterestCreate(**args.model_dump()), db=ctx.db, storage=ctx.storage, current_user=ctx.user
    )
    return f"Interés registrado: {interest.client.name} en {interest.property.address}.", "client", interest.client.id


def _run_log_activity(ctx: ToolContext, args: LogActivityArgs) -> Outcome:
    activity = activity_routes.create_activity(
        payload=ActivityCreate(**args.model_dump()), db=ctx.db, storage=ctx.storage, current_user=ctx.user
    )
    if activity.client:
        return "Quedó anotado en el historial.", "client", activity.client.id
    return "Quedó anotado en el historial.", "property", activity.property.id if activity.property else None


# ---------------------------------------------------------------------------
# Registro
# ---------------------------------------------------------------------------


@dataclass(frozen=True)
class ReadTool:
    name: str
    description: str
    args: type[_Args]
    run: Callable[[ToolContext, Any], Any]


@dataclass(frozen=True)
class WriteTool:
    name: str
    description: str
    args: type[_Args]
    summarize: Callable[[ToolContext, Any], str]
    execute: Callable[[ToolContext, Any], Outcome]


READ_TOOLS: dict[str, ReadTool] = {
    tool.name: tool
    for tool in [
        ReadTool("search_clients", "Busca clientes que el usuario puede ver. Devuelve id, datos de contacto, tipo, estado y dueño.", SearchClientsArgs, _search_clients),
        ReadTool("get_client", "Ficha completa de un cliente por id.", ClientIdArgs, _get_client),
        ReadTool("search_properties", "Busca propiedades con filtros. Devuelve id, dirección, operación, estado, precio y can_edit.", SearchPropertiesArgs, _search_properties),
        ReadTool("get_property", "Ficha completa de una propiedad por id.", PropertyIdArgs, _get_property),
        ReadTool("list_visits", "Visitas (agenda) con filtros por días, responsable, cliente, propiedad o estado. Ordenadas por fecha.", ListVisitsArgs, _list_visits),
        ReadTool("list_proposals", "Propuestas (ofertas) por cliente, propiedad o estado.", ListProposalsArgs, _list_proposals),
        ReadTool("list_interests", "Intereses de clientes en propiedades.", ListByClientPropertyArgs, _list_interests),
        ReadTool("list_activities", "Historial de actividades (lo más nuevo primero) por cliente, propiedad o días.", ListActivitiesArgs, _list_activities),
        ReadTool("list_users", "Usuarios activos (id y nombre), para elegir el responsable de una visita.", NoArgs, _list_users),
        ReadTool("dashboard_summary", "Resumen del panel: próximas visitas del usuario y totales.", NoArgs, _dashboard),
    ]
}

WRITE_TOOLS: dict[str, WriteTool] = {
    tool.name: tool
    for tool in [
        WriteTool("create_client", "Propone crear un cliente.", CreateClientArgs, _summary_create_client, _run_create_client),
        WriteTool("update_client", "Propone modificar datos de un cliente (solo los campos que cambian).", UpdateClientArgs, _summary_update_client, _run_update_client),
        WriteTool("create_property", "Propone cargar una propiedad.", CreatePropertyArgs, _summary_create_property, _run_create_property),
        WriteTool("update_property", "Propone modificar una propiedad (solo los campos que cambian).", UpdatePropertyArgs, _summary_update_property, _run_update_property),
        WriteTool("schedule_visit", "Propone agendar una visita de un cliente a una propiedad.", ScheduleVisitArgs, _summary_schedule_visit, _run_schedule_visit),
        WriteTool("update_visit", "Propone reprogramar una visita o cambiar su estado (realizada, cancelada, no_asistio) o la devolución.", UpdateVisitArgs, _summary_update_visit, _run_update_visit),
        WriteTool("create_proposal", "Propone registrar una propuesta (oferta) de un cliente por una propiedad.", CreateProposalArgs, _summary_create_proposal, _run_create_proposal),
        WriteTool("update_proposal", "Propone cambiar monto, moneda, estado o notas de una propuesta.", UpdateProposalArgs, _summary_update_proposal, _run_update_proposal),
        WriteTool("add_interest", "Propone registrar el interés de un cliente en una propiedad.", AddInterestArgs, _summary_add_interest, _run_add_interest),
        WriteTool("log_activity", "Propone anotar una nota, llamada, whatsapp, email o reunión en el historial.", LogActivityArgs, _summary_log_activity, _run_log_activity),
    ]
}


def _clean_schema(schema: Any) -> Any:
    if isinstance(schema, dict):
        return {key: _clean_schema(value) for key, value in schema.items() if key != "title"}
    if isinstance(schema, list):
        return [_clean_schema(item) for item in schema]
    return schema


def tool_specs() -> list[tuple[str, str, dict[str, Any]]]:
    """(nombre, descripción, JSON Schema) de todas las herramientas, en orden fijo (para la caché)."""
    specs = []
    for tool in [*READ_TOOLS.values(), *WRITE_TOOLS.values()]:
        description = tool.description
        if isinstance(tool, WriteTool):
            description += " No se ejecuta: queda pendiente hasta que el usuario la confirme."
        specs.append((tool.name, description, _clean_schema(tool.args.model_json_schema())))
    return specs


def _validated(model: type[_Args], arguments: dict[str, Any]) -> Any:
    try:
        return model.model_validate(arguments)
    except ValidationError as error:
        # Para el modelo: el nombre real del argumento, así lo puede corregir.
        problems = "; ".join(
            f"{'.'.join(str(part) for part in item['loc'])}: {item['msg']}" for item in error.errors(include_url=False)
        )
        raise ToolError(f"Argumentos inválidos: {problems}") from error


def run_read_tool(ctx: ToolContext, name: str, arguments: dict[str, Any]) -> str:
    tool = READ_TOOLS[name]
    try:
        return to_json(tool.run(ctx, _validated(tool.args, arguments)))
    except HTTPException as error:
        raise ToolError(error_text(error.detail)) from error


def summarize_write_tool(ctx: ToolContext, name: str, arguments: dict[str, Any]) -> tuple[dict[str, Any], str]:
    """Valida la acción y devuelve (argumentos normalizados, resumen). No modifica nada."""
    tool = WRITE_TOOLS[name]
    args = _validated(tool.args, arguments)
    try:
        summary = tool.summarize(ctx, args)
    except HTTPException as error:
        raise ToolError(error_text(error.detail)) from error
    except ValidationError as error:
        raise ToolError(error_text(error.errors(include_url=False))) from error
    return args.model_dump(exclude_unset=True), summary


def execute_action(ctx: ToolContext, name: str, arguments: dict[str, Any]) -> Outcome:
    """Ejecuta una acción confirmada. Los errores salen como ToolError con el motivo."""
    tool = WRITE_TOOLS.get(name)
    if tool is None:
        raise ToolError("Acción desconocida.")
    args = _validated(tool.args, arguments)
    try:
        return tool.execute(ctx, args)
    except HTTPException as error:
        ctx.db.rollback()
        raise ToolError(error_text(error.detail)) from error
    except ValidationError as error:
        ctx.db.rollback()
        raise ToolError(error_text(error.errors(include_url=False))) from error
