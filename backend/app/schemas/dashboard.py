from pydantic import BaseModel


class DashboardAgendaItem(BaseModel):
    title: str
    time: str
    client: str
    property: str
    status: str


class DashboardSummary(BaseModel):
    clients: int
    properties: int
    # Propiedades cargadas por el usuario que consulta.
    my_properties: int
    requests: int
    agenda: int


class DashboardSnapshot(BaseModel):
    summary: DashboardSummary
    # Agenda personal del usuario que consulta. Vacía hasta la semana 5 (Google Calendar).
    agenda: list[DashboardAgendaItem]
