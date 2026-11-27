from fastapi import APIRouter, Depends
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.api.deps import db_session, get_current_user
from app.models.client import Client
from app.models.property import Property
from app.models.user import User
from app.schemas.dashboard import DashboardSnapshot, DashboardSummary

router = APIRouter()


@router.get("", response_model=DashboardSnapshot)
def dashboard(db: Session = Depends(db_session), current_user: User = Depends(get_current_user)) -> DashboardSnapshot:
    client_count = db.scalar(select(func.count()).select_from(Client)) or 0
    property_count = db.scalar(select(func.count()).select_from(Property)) or 0
    my_property_count = (
        db.scalar(select(func.count()).select_from(Property).where(Property.created_by_id == current_user.id)) or 0
    )

    # La agenda es de cada usuario: en la semana 5 se llena con las visitas de su Google Calendar.
    return DashboardSnapshot(
        summary=DashboardSummary(
            clients=client_count,
            properties=property_count,
            my_properties=my_property_count,
            requests=0,
            agenda=0,
        ),
        agenda=[],
    )
