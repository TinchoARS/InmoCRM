from fastapi import APIRouter, Depends, HTTPException, Query, status
from pydantic import AwareDatetime
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.api.deps import db_session, get_current_user
from app.models.crm import Activity
from app.models.user import User
from app.schemas.crm import (
    MANUAL_ACTIVITY_KINDS,
    ActivityCreate,
    ActivityKind,
    ActivityListResponse,
    ActivityRead,
)
from app.services.crm import (
    activity_read,
    field_error,
    get_client_or_422,
    get_property_or_422,
    log_activity,
    not_found,
    visible_to,
)
from app.services.client_access import is_admin
from app.services.storage import Storage, get_storage

router = APIRouter()


@router.get("", response_model=ActivityListResponse)
def list_activities(
    client_id: int | None = Query(default=None),
    property_id: int | None = Query(default=None),
    user_id: int | None = Query(default=None),
    kind: ActivityKind | None = Query(default=None),
    date_from: AwareDatetime | None = Query(default=None, description="Desde (incluido), ISO con zona"),
    date_to: AwareDatetime | None = Query(default=None, description="Hasta (excluido), ISO con zona"),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=30, ge=1, le=100),
    db: Session = Depends(db_session),
    storage: Storage = Depends(get_storage),
    current_user: User = Depends(get_current_user),
) -> ActivityListResponse:
    """Historial, de lo más nuevo a lo más viejo. Sin las actividades de clientes ajenos."""
    query = visible_to(select(Activity), Activity, current_user, also=Activity.client_id.is_(None))
    if not is_admin(current_user):
        query = query.where(Activity.admin_only.is_(False))
    if date_from is not None:
        query = query.where(Activity.occurred_at >= date_from)
    if date_to is not None:
        query = query.where(Activity.occurred_at < date_to)
    if client_id is not None:
        query = query.where(Activity.client_id == client_id)
    if property_id is not None:
        query = query.where(Activity.property_id == property_id)
    if user_id is not None:
        query = query.where(Activity.user_id == user_id)
    if kind is not None:
        query = query.where(Activity.kind == kind)
    total = db.scalar(select(func.count()).select_from(query.subquery())) or 0
    items = db.scalars(
        query.order_by(Activity.occurred_at.desc(), Activity.id.desc()).offset((page - 1) * page_size).limit(page_size)
    ).unique()
    return ActivityListResponse(
        items=[activity_read(item, storage) for item in items], total=total, page=page, page_size=page_size
    )


@router.post("", response_model=ActivityRead, status_code=status.HTTP_201_CREATED)
def create_activity(
    payload: ActivityCreate,
    db: Session = Depends(db_session),
    storage: Storage = Depends(get_storage),
    current_user: User = Depends(get_current_user),
) -> ActivityRead:
    if payload.client_id is None and payload.property_id is None:
        raise field_error("client_id", "Elegí un cliente o una propiedad")
    client = get_client_or_422(db, payload.client_id, current_user) if payload.client_id is not None else None
    item = get_property_or_422(db, payload.property_id) if payload.property_id is not None else None
    activity = log_activity(
        db,
        kind=payload.kind,
        description=payload.description,
        user=current_user,
        client=client,
        property=item,
        occurred_at=payload.occurred_at,
    )
    db.commit()
    db.refresh(activity)
    return activity_read(activity, storage)


@router.delete("/{activity_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_activity(
    activity_id: int,
    db: Session = Depends(db_session),
    current_user: User = Depends(get_current_user),
) -> None:
    """Solo las manuales, y solo su autor o un admin. Las automáticas son el registro de lo que pasó."""
    activity = db.get(Activity, activity_id)
    if activity is None:
        raise not_found("Actividad no encontrada")
    if activity.kind not in MANUAL_ACTIVITY_KINDS:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT, detail="Las actividades automáticas no se pueden borrar"
        )
    if current_user.role != "admin" and activity.user_id != current_user.id:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Solo el autor o un admin la puede borrar")
    db.delete(activity)
    db.commit()
