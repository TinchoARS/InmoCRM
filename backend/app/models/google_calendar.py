from datetime import datetime

from sqlalchemy import JSON, DateTime, ForeignKey, Integer, String, Text, func
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base

DEFAULT_REMINDER_MINUTES = [60, 1440]


class GoogleCalendarConnection(Base):
    """Calendario de Google conectado por un usuario: sus visitas se copian ahí como eventos."""

    __tablename__ = "google_calendar_connections"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    user_id: Mapped[int] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), nullable=False, unique=True, index=True
    )
    google_email: Mapped[str | None] = mapped_column(String(255), nullable=True)
    # Cifrado con Fernet: nunca se guarda en claro.
    refresh_token_encrypted: Mapped[str] = mapped_column(Text, nullable=False)
    calendar_id: Mapped[str] = mapped_column(String(255), nullable=False, default="primary")
    # Avisos de Google (notificación) en minutos antes de la visita.
    reminder_minutes: Mapped[list[int]] = mapped_column(
        JSON, nullable=False, default=lambda: list(DEFAULT_REMINDER_MINUTES)
    )
    # conectado | revocado (el usuario quitó el acceso desde Google o venció).
    status: Mapped[str] = mapped_column(String(20), nullable=False, default="conectado")
    last_error: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now(), nullable=False
    )

    user = relationship("User", lazy="joined")


class GooglePendingDeletion(Base):
    """Evento que hay que borrar de Google y no se pudo (Google no respondió o el acceso estaba
    revocado). Se reintenta en la próxima sincronización del usuario."""

    __tablename__ = "google_pending_deletions"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    event_id: Mapped[str] = mapped_column(String(1024), nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), nullable=False)
