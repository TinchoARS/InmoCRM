from typing import Literal

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import func, or_, select, update
from sqlalchemy.orm import Session

from app.api.deps import db_session, get_current_user
from app.models.client import Client
from app.models.property import Property
from app.models.user import User
from app.schemas.client import (
    ClientCreate,
    ClientListResponse,
    ClientRead,
    ClientSharesUpdate,
    ClientSource,
    ClientStatus,
    ClientType,
    ClientUpdate,
)
from app.models.crm import Activity, Visit
from app.services.google_calendar import GoogleApi, get_google_api, remove_events_where
from app.services.client_access import (
    can_manage,
    get_visible_client_or_404,
    is_admin,
    owned_or_shared,
)
from app.services.crm import client_name, field_error, log_activity

router = APIRouter()


def _apply_filters(
    query,
    *,
    q: str | None,
    status: str | None,
    client_type: str | None,
    source: str | None,
):
    if q:
        term = f"%{q.strip()}%"
        query = query.where(
            or_(
                Client.first_name.ilike(term),
                Client.last_name.ilike(term),
                func.concat(Client.first_name, " ", Client.last_name).ilike(term),
                Client.email.ilike(term),
                Client.phone.ilike(term),
            )
        )

    if status:
        query = query.where(Client.status == status)

    if client_type:
        query = query.where(Client.client_type == client_type)

    if source:
        query = query.where(Client.source == source)

    return query


def _forbidden(detail: str) -> HTTPException:
    return HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail=detail)


def _set_owned_properties(db: Session, client: Client, property_ids: list[int] | None, user: User) -> None:
    """Vincula al propietario con propiedades existentes (lista completa) y lo deja en el historial.

    Si el cliente deja de ser propietario, se desvinculan sus propiedades.
    """
    if client.client_type != "propietario":
        if property_ids:
            raise field_error("property_ids", "Solo un cliente propietario puede tener propiedades")
        property_ids = [] if client.owned_properties else None
    if property_ids is None:
        return

    wanted_ids = set(property_ids)
    items = list(db.scalars(select(Property).where(Property.id.in_(wanted_ids)))) if wanted_ids else []
    if len(items) != len(wanted_ids):
        raise field_error("property_ids", "Alguna de las propiedades no existe")
    taken = [item for item in items if item.owner_client_id not in (None, client.id)]
    if taken:
        raise field_error(
            "property_ids",
            f"{', '.join(item.address for item in taken)} ya tiene otro propietario cargado",
        )

    current = {item.id: item for item in client.owned_properties}
    for item in items:
        if item.id not in current:
            item.owner_client_id = client.id
            log_activity(
                db,
                kind="propietario_asignado",
                description=f"{client_name(client)} figura como propietario de {item.address}.",
                user=user,
                client=client,
                property=item,
            )
    for item_id, item in current.items():
        if item_id not in wanted_ids:
            item.owner_client_id = None
            log_activity(
                db,
                kind="propietario_quitado",
                description=f"{client_name(client)} ya no figura como propietario de {item.address}.",
                user=user,
                client=client,
                property=item,
            )


@router.get("", response_model=ClientListResponse)
def list_clients(
    db: Session = Depends(db_session),
    current_user: User = Depends(get_current_user),
    q: str | None = Query(default=None, description="Buscar por nombre, email o teléfono"),
    status: ClientStatus | None = Query(default=None),
    client_type: ClientType | None = Query(default=None),
    source: ClientSource | None = Query(default=None),
    scope: Literal["mine", "all"] = Query(
        default="mine",
        description="mine: los míos y los compartidos conmigo. all: todos (solo admin).",
    ),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
) -> ClientListResponse:
    if scope == "all" and not is_admin(current_user):
        raise _forbidden("Solo un administrador puede ver los clientes de todos")

    base_query = select(Client)
    if scope == "mine":
        base_query = base_query.where(owned_or_shared(current_user))
    filtered_query = _apply_filters(base_query, q=q, status=status, client_type=client_type, source=source)

    total = db.scalar(select(func.count()).select_from(filtered_query.subquery())) or 0

    items = db.scalars(
        filtered_query.order_by(Client.created_at.desc(), Client.id.desc())
        .offset((page - 1) * page_size)
        .limit(page_size)
    ).unique()

    return ClientListResponse(
        items=[ClientRead.model_validate(item) for item in items],
        total=total,
        page=page,
        page_size=page_size,
    )


@router.post("", response_model=ClientRead, status_code=status.HTTP_201_CREATED)
def create_client(
    payload: ClientCreate,
    db: Session = Depends(db_session),
    current_user: User = Depends(get_current_user),
) -> ClientRead:
    client = Client(**payload.model_dump(exclude={"property_ids"}), owner_id=current_user.id)
    db.add(client)
    db.flush()
    _set_owned_properties(db, client, payload.property_ids or None, current_user)
    log_activity(
        db,
        kind="cliente_creado",
        description=f"Se cargó el cliente {client_name(client)} ({client.client_type}).",
        user=current_user,
        client=client,
    )
    db.commit()
    db.refresh(client)
    return ClientRead.model_validate(client)


@router.get("/{client_id}", response_model=ClientRead)
def get_client(
    client_id: int, db: Session = Depends(db_session), current_user: User = Depends(get_current_user)
) -> ClientRead:
    return ClientRead.model_validate(get_visible_client_or_404(db, client_id, current_user))


# Campos que quedan nombrados en el historial cuando cambian (sin los valores: pueden ser datos personales).
_CLIENT_FIELD_LABELS = {
    "first_name": "nombre",
    "last_name": "apellido",
    "email": "email",
    "phone": "teléfono",
    "client_type": "tipo",
    "status": "estado",
    "source": "origen",
    "notes": "notas",
}


@router.patch("/{client_id}", response_model=ClientRead)
def update_client(
    client_id: int,
    payload: ClientUpdate,
    db: Session = Depends(db_session),
    current_user: User = Depends(get_current_user),
) -> ClientRead:
    client = get_visible_client_or_404(db, client_id, current_user)

    updates = payload.model_dump(exclude_unset=True)
    property_ids = updates.pop("property_ids", None)
    new_owner_id = updates.pop("owner_id", None)
    if new_owner_id is not None and new_owner_id != client.owner_id:
        _reassign_owner(db, client, new_owner_id, current_user)
    changed: list[str] = []
    for field, value in updates.items():
        # Los obligatorios no se vacían: un null explícito se ignora.
        if value is None and field not in ("email", "notes"):
            continue
        if getattr(client, field) != value:
            changed.append(_CLIENT_FIELD_LABELS.get(field, field))
        setattr(client, field, value)
    _set_owned_properties(db, client, property_ids, current_user)
    if changed:
        log_activity(
            db,
            kind="cliente_actualizado",
            description=f"{client_name(client)}: cambió {', '.join(changed)}.",
            user=current_user,
            client=client,
        )

    db.commit()
    db.refresh(client)
    return ClientRead.model_validate(client)


def _reassign_owner(db: Session, client: Client, new_owner_id: int, current_user: User) -> None:
    """Pasa el cliente a otro usuario (p. ej. de alguien que se fue). Solo admin."""
    if not is_admin(current_user):
        raise _forbidden("Solo un administrador puede cambiar el dueño de un cliente")
    new_owner = db.get(User, new_owner_id)
    if new_owner is None or not new_owner.is_active:
        raise field_error("owner_id", "El usuario no existe o está desactivado")
    previous = client.owner.name if client.owner else "sin dueño"
    client.owner = new_owner
    # Ya es el dueño: no hace falta que siga en la lista de compartidos.
    client.shared_with = [user for user in client.shared_with if user.id != new_owner.id]
    log_activity(
        db,
        kind="cliente_reasignado",
        description=f"{client_name(client)}: pasó de {previous} a {new_owner.name}.",
        user=current_user,
        client=client,
    )


@router.put("/{client_id}/shares", response_model=ClientRead)
def update_client_shares(
    client_id: int,
    payload: ClientSharesUpdate,
    db: Session = Depends(db_session),
    current_user: User = Depends(get_current_user),
) -> ClientRead:
    """Comparte el cliente con compañeros (lista completa). Solo el dueño o un admin."""
    client = get_visible_client_or_404(db, client_id, current_user)
    if not can_manage(client, current_user):
        raise _forbidden("Solo quien cargó el cliente puede compartirlo")

    wanted_ids = {user_id for user_id in payload.user_ids if user_id != client.owner_id}
    users = list(db.scalars(select(User).where(User.id.in_(wanted_ids)))) if wanted_ids else []
    if len(users) != len(wanted_ids) or any(not user.is_active for user in users):
        raise field_error("user_ids", "Alguno de los usuarios no existe o está desactivado")

    before = {user.id: user for user in client.shared_with}
    after = {user.id: user for user in users}
    added = sorted((after[i].name for i in after.keys() - before.keys()))
    removed = sorted((before[i].name for i in before.keys() - after.keys()))
    client.shared_with = sorted(users, key=lambda user: user.name)

    changes = []
    if added:
        changes.append(f"compartido con {', '.join(added)}")
    if removed:
        changes.append(f"ya no se comparte con {', '.join(removed)}")
    if changes:
        log_activity(
            db,
            kind="cliente_compartido",
            description=f"{client_name(client)}: {'; '.join(changes)}.",
            user=current_user,
            client=client,
        )
    db.commit()
    db.refresh(client)
    return ClientRead.model_validate(client)


@router.delete("/{client_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_client(
    client_id: int,
    db: Session = Depends(db_session),
    google: GoogleApi = Depends(get_google_api),
    current_user: User = Depends(get_current_user),
) -> None:
    """Solo el dueño o un admin. Sus visitas salen también de Google Calendar."""
    client = get_visible_client_or_404(db, client_id, current_user)
    if not can_manage(client, current_user):
        raise _forbidden("Solo quien cargó el cliente o un administrador puede eliminarlo")

    remove_events_where(db, google, Visit.client_id == client.id)
    # Su historial queda, pero solo para los admin (sin el cliente ya no se sabe de quién era).
    db.execute(update(Activity).where(Activity.client_id == client.id).values(admin_only=True))
    log_activity(
        db,
        kind="cliente_eliminado",
        description=f"Se eliminó el cliente {client_name(client)} ({client.phone}).",
        user=current_user,
        admin_only=True,
    )
    db.delete(client)
    db.commit()
