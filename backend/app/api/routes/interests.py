from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.api.deps import db_session, get_current_user
from app.services.permissions import can_delete_interest, forbidden
from app.models.crm import Interest
from app.models.user import User
from app.schemas.crm import InterestCreate, InterestListResponse, InterestRead, InterestUpdate
from app.services.crm import (
    LEVEL_LABELS,
    client_name,
    check_visible,
    get_client_or_422,
    get_property_or_422,
    interest_read,
    log_activity,
    not_found,
    visible_to,
)
from app.services.storage import Storage, get_storage

router = APIRouter()

DUPLICATE = "Ese cliente ya tiene registrado un interés en esta propiedad"


@router.get("", response_model=InterestListResponse)
def list_interests(
    client_id: int | None = Query(default=None),
    property_id: int | None = Query(default=None),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=50, ge=1, le=100),
    db: Session = Depends(db_session),
    storage: Storage = Depends(get_storage),
    current_user: User = Depends(get_current_user),
) -> InterestListResponse:
    query = visible_to(select(Interest), Interest, current_user)
    if client_id is not None:
        query = query.where(Interest.client_id == client_id)
    if property_id is not None:
        query = query.where(Interest.property_id == property_id)
    total = db.scalar(select(func.count()).select_from(query.subquery())) or 0
    items = db.scalars(
        query.order_by(Interest.updated_at.desc(), Interest.id.desc()).offset((page - 1) * page_size).limit(page_size)
    ).unique()
    return InterestListResponse(
        items=[interest_read(item, storage, current_user) for item in items], total=total, page=page, page_size=page_size
    )


@router.post("", response_model=InterestRead, status_code=status.HTTP_201_CREATED)
def create_interest(
    payload: InterestCreate,
    db: Session = Depends(db_session),
    storage: Storage = Depends(get_storage),
    current_user: User = Depends(get_current_user),
) -> InterestRead:
    client = get_client_or_422(db, payload.client_id, current_user)
    item = get_property_or_422(db, payload.property_id)
    exists = db.scalar(
        select(Interest.id).where(Interest.client_id == client.id, Interest.property_id == item.id)
    )
    if exists is not None:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=DUPLICATE)

    interest = Interest(**payload.model_dump(), created_by_id=current_user.id)
    db.add(interest)
    log_activity(
        db,
        kind="interes_agregado",
        description=f"{client_name(client)} se interesó en {item.address} (interés {LEVEL_LABELS[payload.level]}).",
        user=current_user,
        client=client,
        property=item,
    )
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=DUPLICATE) from None
    db.refresh(interest)
    return interest_read(interest, storage, current_user)


@router.patch("/{interest_id}", response_model=InterestRead)
def update_interest(
    interest_id: int,
    payload: InterestUpdate,
    db: Session = Depends(db_session),
    storage: Storage = Depends(get_storage),
    current_user: User = Depends(get_current_user),
) -> InterestRead:
    interest = db.get(Interest, interest_id)
    if interest is None:
        raise not_found("Interés no encontrado")
    check_visible(interest.client, current_user, "Interés no encontrado")
    updates = payload.model_dump(exclude_unset=True)
    if updates.get("level") is None:
        updates.pop("level", None)
    old_level = interest.level
    for field, value in updates.items():
        setattr(interest, field, value)
    if interest.level != old_level:
        log_activity(
            db,
            kind="interes_actualizado",
            description=(
                f"Interés de {client_name(interest.client)} en {interest.property.address}: "
                f"{LEVEL_LABELS[old_level]} → {LEVEL_LABELS[interest.level]}."
            ),
            user=current_user,
            client=interest.client,
            property=interest.property,
        )
    db.commit()
    db.refresh(interest)
    return interest_read(interest, storage, current_user)


@router.delete("/{interest_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_interest(
    interest_id: int,
    db: Session = Depends(db_session),
    current_user: User = Depends(get_current_user),
) -> None:
    interest = db.get(Interest, interest_id)
    if interest is None:
        raise not_found("Interés no encontrado")
    check_visible(interest.client, current_user, "Interés no encontrado")
    if not can_delete_interest(interest, current_user):
        raise forbidden("Solo quien cargó el interés, el dueño del cliente o un administrador pueden quitarlo")
    log_activity(
        db,
        kind="interes_eliminado",
        description=f"Se quitó el interés de {client_name(interest.client)} en {interest.property.address}.",
        user=current_user,
        client=interest.client,
        property=interest.property,
    )
    db.delete(interest)
    db.commit()
