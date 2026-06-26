from fastapi import APIRouter

from app.schemas.dashboard import DashboardSnapshot, DashboardSummary

router = APIRouter()


@router.get("", response_model=DashboardSnapshot)
def dashboard() -> DashboardSnapshot:
    return DashboardSnapshot(
        summary=DashboardSummary(clients=12, properties=8, requests=5, agenda=3),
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
