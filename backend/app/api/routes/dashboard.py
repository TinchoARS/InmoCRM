from fastapi import APIRouter, Depends
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.api.deps import db_session
from app.models.client import Client
from app.models.property import Property
from app.schemas.dashboard import DashboardSnapshot, DashboardSummary

router = APIRouter()


@router.get("", response_model=DashboardSnapshot)
def dashboard(db: Session = Depends(db_session)) -> DashboardSnapshot:
    client_count = db.scalar(select(func.count()).select_from(Client)) or 0
    property_count = db.scalar(select(func.count()).select_from(Property)) or 0

    return DashboardSnapshot(
        summary=DashboardSummary(
            clients=client_count,
            properties=property_count,
            requests=0,
            agenda=0,
        ),
        agenda=[
            {
                "title": "Llamada de seguimiento",
                "time": "09:30",
                "client": "Mariana Lopez",
                "property": "Rivadavia 1450",
                "status": "Pendiente",
            },
            {
                "title": "Visita a propiedad",
                "time": "11:00",
                "client": "Julian Perez",
                "property": "Juncal 3200",
                "status": "Confirmada",
            },
            {
                "title": "Revisar propuesta",
                "time": "16:00",
                "client": "Laura Gomez",
                "property": "San Martin 880",
                "status": "En proceso",
            },
        ],
    )
