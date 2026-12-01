from datetime import datetime
from typing import Annotated, Literal

from pydantic import BaseModel, Field, field_validator

# Google permite hasta 5 avisos por evento y como mucho 4 semanas antes.
ReminderMinutes = Annotated[int, Field(ge=0, le=40320)]


class GoogleCalendarStatus(BaseModel):
    """Estado de la conexión del usuario actual."""

    # False si el servidor no tiene credenciales de Google: la agenda funciona sin sincronizar.
    enabled: bool
    connected: bool
    # conectado | revocado (hay que volver a conectar). null si nunca se conectó.
    status: Literal["conectado", "revocado"] | None = None
    google_email: str | None = None
    reminder_minutes: list[int] = []
    last_error: str | None = None
    connected_at: datetime | None = None


class GoogleConnectResponse(BaseModel):
    """URL de Google a la que el navegador tiene que ir para dar permiso."""

    authorization_url: str


class GoogleCallbackRequest(BaseModel):
    """Lo que Google devuelve en la URL de retorno (?code=...&state=...)."""

    code: str = Field(min_length=1, max_length=2048)
    state: str = Field(min_length=1, max_length=4096)


class GoogleSettingsUpdate(BaseModel):
    """Avisos de Google en minutos antes de cada visita (lista vacía: sin avisos)."""

    reminder_minutes: list[ReminderMinutes] = Field(max_length=5)

    @field_validator("reminder_minutes")
    @classmethod
    def _unique_sorted(cls, value: list[int]) -> list[int]:
        return sorted(set(value))


class GoogleSyncResult(GoogleCalendarStatus):
    synced: int = 0
    failed: int = 0


class GooglePullResult(BaseModel):
    """Visitas que el usuario movió en su Google Calendar y se reprogramaron en el CRM."""

    updated: int = 0
