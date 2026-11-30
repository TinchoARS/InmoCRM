from datetime import UTC, datetime

from fastapi import APIRouter, Depends
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.api.deps import db_session, get_current_user
from app.models.client import Client
from app.models.crm import Proposal, Visit
from app.models.property import Property
from app.models.user import User
from app.schemas.dashboard import DashboardSnapshot, DashboardSummary
from app.services.client_access import owned_or_shared
from app.services.crm import LOCAL_TZ, visible_to, visit_read
from app.services.storage import Storage, get_storage

router = APIRouter()

AGENDA_SIZE = 5


def _count(db: Session, query) -> int:
    return db.scalar(select(func.count()).select_from(query.subquery())) or 0


@router.get("", response_model=DashboardSnapshot)
def dashboard(
    db: Session = Depends(db_session),
    storage: Storage = Depends(get_storage),
    current_user: User = Depends(get_current_user),
) -> DashboardSnapshot:
    # "Desde hoy" en hora de Argentina: las visitas de esta mañana siguen en la agenda.
    today = datetime.now(LOCAL_TZ).replace(hour=0, minute=0, second=0, microsecond=0).astimezone(UTC)
    my_agenda = select(Visit).where(
        Visit.assigned_to_id == current_user.id,
        Visit.status == "programada",
        Visit.scheduled_at >= today,
    )
    upcoming = db.scalars(my_agenda.order_by(Visit.scheduled_at, Visit.id).limit(AGENDA_SIZE)).unique()

    return DashboardSnapshot(
        summary=DashboardSummary(
            # Mis clientes: los que cargué y los compartidos conmigo.
            clients=_count(db, select(Client.id).where(owned_or_shared(current_user))),
            properties=_count(db, select(Property.id)),
            my_properties=_count(db, select(Property.id).where(Property.created_by_id == current_user.id)),
            pending_proposals=_count(
                db,
                visible_to(
                    select(Proposal.id).where(Proposal.status.in_(("pendiente", "contraoferta"))),
                    Proposal,
                    current_user,
                ),
            ),
            agenda=_count(db, my_agenda),
        ),
        agenda=[visit_read(item, storage, current_user) for item in upcoming],
    )
