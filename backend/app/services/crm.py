"""Lógica compartida de la relación cliente-propiedad: referencias, validaciones e historial."""

from datetime import UTC, datetime, timedelta, timezone

from fastapi import HTTPException, status
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.models.client import Client
from app.models.crm import Activity, Interest, Proposal, Visit
from app.models.property import Property
from app.models.user import User
from app.schemas.crm import (
    MANUAL_ACTIVITY_KINDS,
    ActivityRead,
    ClientRef,
    InterestRead,
    PropertyRef,
    ProposalRead,
    UserRef,
    VisitRead,
)
from app.services.client_access import can_see, is_admin, owned_or_shared
from app.services.permissions import can_delete_interest, can_edit_proposal, can_edit_visit
from app.services.storage import Storage

# Argentina no tiene horario de verano: UTC−3 fijo (evita depender de tzdata en Windows).
LOCAL_TZ = timezone(timedelta(hours=-3), "ART")

LEVEL_LABELS = {"alto": "alto", "medio": "medio", "bajo": "bajo"}
VISIT_STATUS_LABELS = {
    "programada": "programada",
    "realizada": "realizada",
    "cancelada": "cancelada",
    "no_asistio": "el cliente no asistió",
}
PROPOSAL_STATUS_LABELS = {
    "pendiente": "pendiente",
    "contraoferta": "contraoferta",
    "aceptada": "aceptada",
    "rechazada": "rechazada",
    "retirada": "retirada",
}


# ---------------------------------------------------------------------------
# Fechas y textos
# ---------------------------------------------------------------------------


def as_utc(value: datetime) -> datetime:
    """SQLite devuelve fechas sin zona: se interpretan como UTC (Postgres ya las trae con zona)."""
    return value.replace(tzinfo=UTC) if value.tzinfo is None else value.astimezone(UTC)


def local_text(value: datetime) -> str:
    return as_utc(value).astimezone(LOCAL_TZ).strftime("%d/%m/%Y %H:%M")


def money_text(amount: float, currency: str) -> str:
    whole = f"{amount:,.0f}" if float(amount).is_integer() else f"{amount:,.2f}"
    # Formato argentino: punto de miles y coma decimal.
    return f"{currency} " + whole.replace(",", "§").replace(".", ",").replace("§", ".")


def client_name(client: Client) -> str:
    return f"{client.first_name} {client.last_name}".strip()


# ---------------------------------------------------------------------------
# Referencias
# ---------------------------------------------------------------------------


def client_ref(client: Client) -> ClientRef:
    return ClientRef(id=client.id, name=client_name(client), phone=client.phone)


def property_ref(item: Property, storage: Storage) -> PropertyRef:
    cover = item.images[0] if item.images else None
    return PropertyRef(
        id=item.id,
        address=item.address,
        operation_type=item.operation_type,
        status=item.status,
        price=item.price,
        currency=item.currency,
        cover_thumb=storage.url(cover.thumb_key) if cover else None,
    )


def user_ref(user: User | None) -> UserRef | None:
    return UserRef.model_validate(user) if user else None


def interest_read(item: Interest, storage: Storage, viewer: User | None = None) -> InterestRead:
    return InterestRead(
        id=item.id,
        level=item.level,
        notes=item.notes,
        client=client_ref(item.client),
        property=property_ref(item.property, storage),
        created_by=user_ref(item.created_by),
        created_at=item.created_at,
        updated_at=item.updated_at,
        can_delete=viewer is not None and can_delete_interest(item, viewer),
    )


def visit_read(item: Visit, storage: Storage, viewer: User | None = None) -> VisitRead:
    return VisitRead(
        id=item.id,
        scheduled_at=as_utc(item.scheduled_at),
        duration_minutes=item.duration_minutes,
        status=item.status,
        notes=item.notes,
        feedback=item.feedback,
        client=client_ref(item.client),
        property=property_ref(item.property, storage),
        assigned_to=user_ref(item.assigned_to),
        created_by=user_ref(item.created_by),
        created_at=item.created_at,
        updated_at=item.updated_at,
        google_synced=bool(item.google_event_id) and item.google_event_owner_id == item.assigned_to_id,
        google_sync_error=item.google_sync_error,
        can_edit=viewer is not None and can_edit_visit(item, viewer),
    )


def proposal_read(item: Proposal, storage: Storage, viewer: User | None = None) -> ProposalRead:
    return ProposalRead(
        id=item.id,
        amount=item.amount,
        currency=item.currency,
        status=item.status,
        notes=item.notes,
        client=client_ref(item.client),
        property=property_ref(item.property, storage),
        created_by=user_ref(item.created_by),
        created_at=item.created_at,
        updated_at=item.updated_at,
        can_edit=viewer is not None and can_edit_proposal(item, viewer),
    )


def activity_read(item: Activity, storage: Storage) -> ActivityRead:
    return ActivityRead(
        id=item.id,
        kind=item.kind,
        description=item.description,
        is_manual=item.kind in MANUAL_ACTIVITY_KINDS,
        client=client_ref(item.client) if item.client else None,
        property=property_ref(item.property, storage) if item.property else None,
        user=user_ref(item.user),
        occurred_at=as_utc(item.occurred_at),
        created_at=item.created_at,
    )


# ---------------------------------------------------------------------------
# Validaciones
# ---------------------------------------------------------------------------


def field_error(field: str, message: str) -> HTTPException:
    """422 con el mismo formato que Pydantic, para que el frontend lo muestre bajo el campo."""
    return HTTPException(
        status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
        detail=[{"type": "value_error", "loc": ["body", field], "msg": message}],
    )


def get_client_or_422(db: Session, client_id: int, user: User) -> Client:
    # Un cliente ajeno (ni propio ni compartido) se trata como inexistente.
    client = db.get(Client, client_id)
    if client is None or not can_see(client, user):
        raise field_error("client_id", "El cliente no existe")
    return client


def visible_to(query, model, user: User, *, also=None):
    """Filtra intereses, visitas, propuestas o actividades a los de clientes que el usuario ve.
    El admin ve todo. `also` agrega otra condición que alcanza (ej. visitas asignadas a él)."""
    if is_admin(user):
        return query
    condition = model.client_id.in_(select(Client.id).where(owned_or_shared(user)))
    if also is not None:
        condition = condition | also
    return query.where(condition)


def check_visible(client: Client | None, user: User, detail: str, *, assigned_to_id: int | None = None) -> None:
    """404 si el registro es de un cliente que el usuario no ve (salvo una visita asignada a él)."""
    if assigned_to_id is not None and assigned_to_id == user.id:
        return
    if client is not None and not can_see(client, user):
        raise not_found(detail)


def get_property_or_422(db: Session, property_id: int) -> Property:
    item = db.get(Property, property_id)
    if item is None:
        raise field_error("property_id", "La propiedad no existe")
    return item


def get_active_user_or_422(db: Session, user_id: int) -> User:
    user = db.get(User, user_id)
    if user is None or not user.is_active:
        raise field_error("assigned_to_id", "El usuario no existe o está desactivado")
    return user


def not_found(detail: str) -> HTTPException:
    return HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=detail)


# ---------------------------------------------------------------------------
# Historial
# ---------------------------------------------------------------------------


def log_activity(
    db: Session,
    *,
    kind: str,
    description: str,
    user: User | None,
    client: Client | None = None,
    property: Property | None = None,
    occurred_at: datetime | None = None,
    admin_only: bool = False,
) -> Activity:
    activity = Activity(
        kind=kind,
        description=description,
        user_id=user.id if user else None,
        client_id=client.id if client else None,
        property_id=property.id if property else None,
        admin_only=admin_only,
    )
    if occurred_at is not None:
        activity.occurred_at = as_utc(occurred_at)
    db.add(activity)
    return activity


def ensure_interest(db: Session, client: Client, item: Property, user: User) -> Interest:
    """Devuelve el interés del cliente en la propiedad; si no existe lo crea (nivel medio).

    El alta va en un savepoint: si otra solicitud lo creó al mismo tiempo, la restricción única
    corta solo el savepoint y se usa el existente (sin duplicar el historial).
    """
    query = select(Interest).where(Interest.client_id == client.id, Interest.property_id == item.id)
    interest = db.scalar(query)
    if interest is None:
        try:
            with db.begin_nested():
                interest = Interest(client_id=client.id, property_id=item.id, level="medio", created_by_id=user.id)
                db.add(interest)
        except IntegrityError:
            return db.scalar(query)
        log_activity(
            db,
            kind="interes_agregado",
            description=f"{client_name(client)} se interesó en {item.address} (interés medio).",
            user=user,
            client=client,
            property=item,
        )
    return interest


# ---------------------------------------------------------------------------
# Agenda
# ---------------------------------------------------------------------------

MAX_VISIT_MINUTES = 480


def lock_agenda(db: Session, user_id: int) -> None:
    """Serializa los cambios en la agenda de un usuario (bloquea su fila hasta el commit), para que
    dos solicitudes simultáneas no pasen ambas el control de superposición. SQLite lo ignora."""
    db.execute(select(User.id).where(User.id == user_id).with_for_update())


def find_overlaps(
    db: Session,
    *,
    user_id: int,
    start: datetime,
    duration_minutes: int,
    exclude_id: int | None = None,
) -> list[Visit]:
    """Visitas programadas del mismo responsable que se superponen con [start, start + duración)."""
    start = as_utc(start)
    end = start + timedelta(minutes=duration_minutes)
    query = select(Visit).where(
        Visit.assigned_to_id == user_id,
        Visit.status == "programada",
        # Ventana amplia en SQL (la visita más larga dura 8 h) y el cruce exacto en Python,
        # para no depender de la aritmética de fechas de cada base.
        Visit.scheduled_at > start - timedelta(minutes=MAX_VISIT_MINUTES),
        Visit.scheduled_at < end,
    )
    if exclude_id is not None:
        query = query.where(Visit.id != exclude_id)
    overlaps = []
    for other in db.scalars(query.order_by(Visit.scheduled_at)).unique():
        other_start = as_utc(other.scheduled_at)
        if other_start < end and start < other_start + timedelta(minutes=other.duration_minutes):
            overlaps.append(other)
    return overlaps
