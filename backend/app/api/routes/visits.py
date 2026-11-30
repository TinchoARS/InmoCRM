from datetime import datetime
from typing import Literal

from fastapi import APIRouter, Depends, Query, status
from fastapi.responses import JSONResponse
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.api.deps import db_session, get_current_user, require_admin
from app.services.permissions import can_edit_visit, forbidden
from app.models.crm import Visit
from app.models.user import User
from app.schemas.crm import VisitConflict, VisitCreate, VisitListResponse, VisitRead, VisitStatus, VisitUpdate
from app.services.crm import (
    VISIT_STATUS_LABELS,
    as_utc,
    client_name,
    ensure_interest,
    find_overlaps,
    lock_agenda,
    get_active_user_or_422,
    check_visible,
    get_client_or_422,
    get_property_or_422,
    local_text,
    log_activity,
    not_found,
    visible_to,
    visit_read,
)
from app.services.google_calendar import GoogleApi, get_google_api, remove_visit_event, sync_visit
from app.services.storage import Storage, get_storage

router = APIRouter()

CONFLICT_RESPONSE = {409: {"model": VisitConflict, "description": "El responsable ya tiene una visita a esa hora"}}


def _conflict(user: User, overlaps: list[Visit], storage: Storage) -> JSONResponse:
    body = VisitConflict(
        detail=f"{user.name} ya tiene una visita programada en ese horario",
        conflicts=[visit_read(item, storage) for item in overlaps],
    )
    return JSONResponse(status_code=status.HTTP_409_CONFLICT, content=body.model_dump(mode="json"))


@router.get("", response_model=VisitListResponse)
def list_visits(
    client_id: int | None = Query(default=None),
    property_id: int | None = Query(default=None),
    assigned_to: int | None = Query(default=None, description="Id del responsable (la agenda de un usuario)"),
    status_filter: VisitStatus | None = Query(default=None, alias="status"),
    date_from: datetime | None = Query(default=None, description="Desde (incluido), con zona horaria"),
    date_to: datetime | None = Query(default=None, description="Hasta (excluido), con zona horaria"),
    order: Literal["asc", "desc"] = Query(default="asc"),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=50, ge=1, le=100),
    db: Session = Depends(db_session),
    storage: Storage = Depends(get_storage),
    current_user: User = Depends(get_current_user),
) -> VisitListResponse:
    # Visitas de clientes que veo, más las que me asignaron aunque el cliente no sea mío.
    query = visible_to(select(Visit), Visit, current_user, also=Visit.assigned_to_id == current_user.id)
    if client_id is not None:
        query = query.where(Visit.client_id == client_id)
    if property_id is not None:
        query = query.where(Visit.property_id == property_id)
    if assigned_to is not None:
        query = query.where(Visit.assigned_to_id == assigned_to)
    if status_filter is not None:
        query = query.where(Visit.status == status_filter)
    if date_from is not None:
        query = query.where(Visit.scheduled_at >= as_utc(date_from))
    if date_to is not None:
        query = query.where(Visit.scheduled_at < as_utc(date_to))

    total = db.scalar(select(func.count()).select_from(query.subquery())) or 0
    ordering = Visit.scheduled_at.asc() if order == "asc" else Visit.scheduled_at.desc()
    items = db.scalars(query.order_by(ordering, Visit.id).offset((page - 1) * page_size).limit(page_size)).unique()
    return VisitListResponse(
        items=[visit_read(item, storage, current_user) for item in items], total=total, page=page, page_size=page_size
    )


@router.get("/{visit_id}", response_model=VisitRead)
def get_visit(
    visit_id: int,
    db: Session = Depends(db_session),
    storage: Storage = Depends(get_storage),
    current_user: User = Depends(get_current_user),
) -> VisitRead:
    visit = db.get(Visit, visit_id)
    if visit is None:
        raise not_found("Visita no encontrada")
    check_visible(visit.client, current_user, "Visita no encontrada", assigned_to_id=visit.assigned_to_id)
    return visit_read(visit, storage, current_user)


@router.post("", response_model=VisitRead, status_code=status.HTTP_201_CREATED, responses=CONFLICT_RESPONSE)
def create_visit(
    payload: VisitCreate,
    db: Session = Depends(db_session),
    storage: Storage = Depends(get_storage),
    google: GoogleApi = Depends(get_google_api),
    current_user: User = Depends(get_current_user),
):
    client = get_client_or_422(db, payload.client_id, current_user)
    item = get_property_or_422(db, payload.property_id)
    assignee = (
        get_active_user_or_422(db, payload.assigned_to_id) if payload.assigned_to_id is not None else current_user
    )
    lock_agenda(db, assignee.id)
    if not payload.allow_overlap:
        overlaps = find_overlaps(
            db, user_id=assignee.id, start=payload.scheduled_at, duration_minutes=payload.duration_minutes
        )
        if overlaps:
            return _conflict(assignee, overlaps, storage)

    visit = Visit(
        client_id=client.id,
        property_id=item.id,
        assigned_to_id=assignee.id,
        created_by_id=current_user.id,
        scheduled_at=as_utc(payload.scheduled_at),
        duration_minutes=payload.duration_minutes,
        notes=payload.notes,
    )
    db.add(visit)
    ensure_interest(db, client, item, current_user)
    log_activity(
        db,
        kind="visita_programada",
        description=(
            f"Visita de {client_name(client)} a {item.address} programada para el "
            f"{local_text(payload.scheduled_at)} (responsable: {assignee.name})."
        ),
        user=current_user,
        client=client,
        property=item,
    )
    db.commit()
    db.refresh(visit)
    sync_visit(db, google, visit)
    return visit_read(visit, storage, current_user)


@router.patch("/{visit_id}", response_model=VisitRead, responses=CONFLICT_RESPONSE)
def update_visit(
    visit_id: int,
    payload: VisitUpdate,
    db: Session = Depends(db_session),
    storage: Storage = Depends(get_storage),
    google: GoogleApi = Depends(get_google_api),
    current_user: User = Depends(get_current_user),
):
    visit = db.get(Visit, visit_id)
    if visit is None:
        raise not_found("Visita no encontrada")
    check_visible(visit.client, current_user, "Visita no encontrada", assigned_to_id=visit.assigned_to_id)
    if not can_edit_visit(visit, current_user):
        raise forbidden(
            "Solo el responsable, quien la agendó, el dueño del cliente o un administrador pueden modificarla"
        )

    updates = payload.model_dump(exclude_unset=True, exclude={"allow_overlap"})
    # Los campos obligatorios no se pueden vaciar: un null explícito se ignora.
    for field in ("scheduled_at", "duration_minutes", "status"):
        if field in updates and updates[field] is None:
            updates.pop(field)

    assignee = visit.assigned_to
    if "assigned_to_id" in updates:
        if updates["assigned_to_id"] is None:
            updates.pop("assigned_to_id")
        else:
            assignee = get_active_user_or_422(db, updates["assigned_to_id"])

    new_start = as_utc(updates.get("scheduled_at", visit.scheduled_at))
    new_duration = updates.get("duration_minutes", visit.duration_minutes)
    new_status = updates.get("status", visit.status)
    timing_changed = (
        new_start != as_utc(visit.scheduled_at)
        or new_duration != visit.duration_minutes
        or (assignee is not None and assignee.id != visit.assigned_to_id)
        or (new_status == "programada" and visit.status != "programada")
    )
    if timing_changed and assignee is not None:
        lock_agenda(db, assignee.id)
    if timing_changed and new_status == "programada" and assignee is not None and not payload.allow_overlap:
        overlaps = find_overlaps(
            db, user_id=assignee.id, start=new_start, duration_minutes=new_duration, exclude_id=visit.id
        )
        if overlaps:
            return _conflict(assignee, overlaps, storage)

    changes: list[str] = []
    if new_start != as_utc(visit.scheduled_at):
        changes.append(f"reprogramada para el {local_text(new_start)}")
    if new_duration != visit.duration_minutes:
        changes.append(f"duración {visit.duration_minutes} → {new_duration} min")
    if assignee is not None and assignee.id != visit.assigned_to_id:
        changes.append(f"nuevo responsable: {assignee.name}")
    if new_status != visit.status:
        label = VISIT_STATUS_LABELS[new_status]
        changes.append(label if new_status == "no_asistio" else f"marcada como {label}")
    feedback = updates.get("feedback")
    if feedback and feedback != visit.feedback:
        changes.append(f"resultado: {feedback[:300]}")
    elif "feedback" in updates and not feedback and visit.feedback:
        changes.append("resultado borrado")
    if "notes" in updates and (updates["notes"] or None) != (visit.notes or None):
        changes.append("notas actualizadas")

    if "scheduled_at" in updates:
        updates["scheduled_at"] = new_start
    for field, value in updates.items():
        setattr(visit, field, value)

    if changes:
        log_activity(
            db,
            kind="visita_actualizada",
            description=f"Visita de {client_name(visit.client)} a {visit.property.address}: {'; '.join(changes)}.",
            user=current_user,
            client=visit.client,
            property=visit.property,
        )
    db.commit()
    db.refresh(visit)
    sync_visit(db, google, visit)
    return visit_read(visit, storage, current_user)


@router.delete("/{visit_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_visit(
    visit_id: int,
    db: Session = Depends(db_session),
    google: GoogleApi = Depends(get_google_api),
    admin: User = Depends(require_admin),
) -> None:
    """Solo admin. Lo habitual es cancelarla (PATCH status=cancelada). El borrado queda en el historial."""
    visit = db.get(Visit, visit_id)
    if visit is None:
        raise not_found("Visita no encontrada")
    log_activity(
        db,
        kind="visita_eliminada",
        description=(
            f"Se eliminó la visita de {client_name(visit.client)} a {visit.property.address} "
            f"del {local_text(visit.scheduled_at)}."
        ),
        user=admin,
        client=visit.client,
        property=visit.property,
    )
    remove_visit_event(db, google, visit)
    db.delete(visit)
    db.commit()
