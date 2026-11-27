from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session

from app.api.deps import db_session, require_admin
from app.models.client import Client
from app.schemas.client import ClientCreate, ClientListResponse, ClientRead, ClientUpdate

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


@router.get("", response_model=ClientListResponse)
def list_clients(
    db: Session = Depends(db_session),
    q: str | None = Query(default=None, description="Buscar por nombre, email o teléfono"),
    status: str | None = Query(default=None),
    client_type: str | None = Query(default=None),
    source: str | None = Query(default=None),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
) -> ClientListResponse:
    base_query = select(Client)
    filtered_query = _apply_filters(base_query, q=q, status=status, client_type=client_type, source=source)

    total = db.scalar(select(func.count()).select_from(filtered_query.subquery())) or 0

    items = db.scalars(
        filtered_query.order_by(Client.created_at.desc())
        .offset((page - 1) * page_size)
        .limit(page_size)
    ).all()

    return ClientListResponse(
        items=[ClientRead.model_validate(item) for item in items],
        total=total,
        page=page,
        page_size=page_size,
    )


@router.post("", response_model=ClientRead, status_code=status.HTTP_201_CREATED)
def create_client(payload: ClientCreate, db: Session = Depends(db_session)) -> ClientRead:
    client = Client(**payload.model_dump())
    db.add(client)
    db.commit()
    db.refresh(client)
    return ClientRead.model_validate(client)


@router.get("/{client_id}", response_model=ClientRead)
def get_client(client_id: int, db: Session = Depends(db_session)) -> ClientRead:
    client = db.get(Client, client_id)
    if client is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Cliente no encontrado")
    return ClientRead.model_validate(client)


@router.patch("/{client_id}", response_model=ClientRead)
def update_client(
    client_id: int, payload: ClientUpdate, db: Session = Depends(db_session)
) -> ClientRead:
    client = db.get(Client, client_id)
    if client is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Cliente no encontrado")

    updates = payload.model_dump(exclude_unset=True)
    for field, value in updates.items():
        setattr(client, field, value)

    db.add(client)
    db.commit()
    db.refresh(client)
    return ClientRead.model_validate(client)


@router.delete("/{client_id}", status_code=status.HTTP_204_NO_CONTENT, dependencies=[Depends(require_admin)])
def delete_client(client_id: int, db: Session = Depends(db_session)) -> None:
    client = db.get(Client, client_id)
    if client is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Cliente no encontrado")

    db.delete(client)
    db.commit()
