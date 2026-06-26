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
    requests: int
    agenda: int


class DashboardSnapshot(BaseModel):
    summary: DashboardSummary
    agenda: list[DashboardAgendaItem]
