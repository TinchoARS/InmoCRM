from pydantic import BaseModel

from app.schemas.crm import VisitRead


class DashboardSummary(BaseModel):
    clients: int
    properties: int
    # Propiedades cargadas por el usuario que consulta.
    my_properties: int
    # Propuestas pendientes o en contraoferta (de todo el equipo).
    pending_proposals: int
    # Visitas programadas del usuario desde hoy en adelante.
    agenda: int


class DashboardSnapshot(BaseModel):
    summary: DashboardSummary
    # Próximas visitas programadas del usuario que consulta (hasta 5), desde hoy.
    agenda: list[VisitRead]
