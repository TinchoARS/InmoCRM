from fastapi import APIRouter, Depends, Query, status
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.api.deps import db_session, get_current_user, require_admin
from app.services.permissions import can_edit_proposal, forbidden
from app.models.crm import Proposal
from app.models.user import User
from app.schemas.crm import ProposalCreate, ProposalListResponse, ProposalRead, ProposalStatus, ProposalUpdate
from app.services.crm import (
    PROPOSAL_STATUS_LABELS,
    client_name,
    ensure_interest,
    check_visible,
    get_client_or_422,
    get_property_or_422,
    log_activity,
    money_text,
    not_found,
    proposal_read,
    visible_to,
)
from app.services.storage import Storage, get_storage

router = APIRouter()


@router.get("", response_model=ProposalListResponse)
def list_proposals(
    client_id: int | None = Query(default=None),
    property_id: int | None = Query(default=None),
    status_filter: ProposalStatus | None = Query(default=None, alias="status"),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=50, ge=1, le=100),
    db: Session = Depends(db_session),
    storage: Storage = Depends(get_storage),
    current_user: User = Depends(get_current_user),
) -> ProposalListResponse:
    query = visible_to(select(Proposal), Proposal, current_user)
    if client_id is not None:
        query = query.where(Proposal.client_id == client_id)
    if property_id is not None:
        query = query.where(Proposal.property_id == property_id)
    if status_filter is not None:
        query = query.where(Proposal.status == status_filter)
    total = db.scalar(select(func.count()).select_from(query.subquery())) or 0
    items = db.scalars(
        query.order_by(Proposal.created_at.desc(), Proposal.id.desc()).offset((page - 1) * page_size).limit(page_size)
    ).unique()
    return ProposalListResponse(
        items=[proposal_read(item, storage, current_user) for item in items], total=total, page=page, page_size=page_size
    )


@router.post("", response_model=ProposalRead, status_code=status.HTTP_201_CREATED)
def create_proposal(
    payload: ProposalCreate,
    db: Session = Depends(db_session),
    storage: Storage = Depends(get_storage),
    current_user: User = Depends(get_current_user),
) -> ProposalRead:
    client = get_client_or_422(db, payload.client_id, current_user)
    item = get_property_or_422(db, payload.property_id)
    proposal = Proposal(**payload.model_dump(), created_by_id=current_user.id)
    db.add(proposal)
    ensure_interest(db, client, item, current_user)
    log_activity(
        db,
        kind="propuesta_creada",
        description=(
            f"Propuesta de {client_name(client)} por {item.address}: "
            f"{money_text(payload.amount, payload.currency)}."
        ),
        user=current_user,
        client=client,
        property=item,
    )
    db.commit()
    db.refresh(proposal)
    return proposal_read(proposal, storage, current_user)


@router.patch("/{proposal_id}", response_model=ProposalRead)
def update_proposal(
    proposal_id: int,
    payload: ProposalUpdate,
    db: Session = Depends(db_session),
    storage: Storage = Depends(get_storage),
    current_user: User = Depends(get_current_user),
) -> ProposalRead:
    proposal = db.get(Proposal, proposal_id)
    if proposal is None:
        raise not_found("Propuesta no encontrada")
    check_visible(proposal.client, current_user, "Propuesta no encontrada")
    if not can_edit_proposal(proposal, current_user):
        raise forbidden("Solo quien cargó la propuesta, el dueño del cliente o un administrador pueden modificarla")

    updates = {
        field: value
        for field, value in payload.model_dump(exclude_unset=True).items()
        # Monto, moneda y estado no se pueden vaciar; las notas sí.
        if value is not None or field == "notes"
    }
    changes: list[str] = []
    new_status = updates.get("status", proposal.status)
    if new_status != proposal.status:
        changes.append(PROPOSAL_STATUS_LABELS[new_status])
    new_amount = updates.get("amount", proposal.amount)
    new_currency = updates.get("currency", proposal.currency)
    if new_amount != proposal.amount or new_currency != proposal.currency:
        changes.append(
            f"monto {money_text(proposal.amount, proposal.currency)} → {money_text(new_amount, new_currency)}"
        )
    if "notes" in updates and (updates["notes"] or None) != (proposal.notes or None):
        changes.append("notas actualizadas")

    for field, value in updates.items():
        setattr(proposal, field, value)
    if changes:
        log_activity(
            db,
            kind="propuesta_actualizada",
            description=(
                f"Propuesta de {client_name(proposal.client)} por {proposal.property.address}: {'; '.join(changes)}."
            ),
            user=current_user,
            client=proposal.client,
            property=proposal.property,
        )
    db.commit()
    db.refresh(proposal)
    return proposal_read(proposal, storage, current_user)


@router.delete("/{proposal_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_proposal(
    proposal_id: int, db: Session = Depends(db_session), admin: User = Depends(require_admin)
) -> None:
    """Solo admin. Lo habitual es marcarla como retirada o rechazada. El borrado queda en el historial."""
    proposal = db.get(Proposal, proposal_id)
    if proposal is None:
        raise not_found("Propuesta no encontrada")
    log_activity(
        db,
        kind="propuesta_eliminada",
        description=(
            f"Se eliminó la propuesta de {client_name(proposal.client)} por {proposal.property.address} "
            f"({money_text(proposal.amount, proposal.currency)})."
        ),
        user=admin,
        client=proposal.client,
        property=proposal.property,
    )
    db.delete(proposal)
    db.commit()
