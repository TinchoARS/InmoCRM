"""Relación cliente-propiedad: intereses, visitas, propuestas e historial de actividades."""

from datetime import datetime
from typing import TYPE_CHECKING

from sqlalchemy import Boolean, DateTime, Float, ForeignKey, Integer, String, Text, UniqueConstraint, false, func
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base

if TYPE_CHECKING:
    from app.models.client import Client
    from app.models.property import Property
    from app.models.user import User


def _created_at() -> Mapped[datetime]:
    return mapped_column(DateTime(timezone=True), server_default=func.now(), nullable=False)


def _updated_at() -> Mapped[datetime]:
    return mapped_column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now(), nullable=False)


def _client_fk() -> Mapped[int]:
    return mapped_column(ForeignKey("clients.id", ondelete="CASCADE"), nullable=False, index=True)


def _property_fk() -> Mapped[int]:
    return mapped_column(ForeignKey("properties.id", ondelete="CASCADE"), nullable=False, index=True)


def _user_fk() -> Mapped[int | None]:
    return mapped_column(ForeignKey("users.id", ondelete="SET NULL"), nullable=True, index=True)


class Interest(Base):
    """Un cliente interesado en una propiedad. Como mucho uno por par cliente-propiedad."""

    __tablename__ = "interests"
    __table_args__ = (UniqueConstraint("client_id", "property_id", name="uq_interests_client_property"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    client_id: Mapped[int] = _client_fk()
    property_id: Mapped[int] = _property_fk()
    level: Mapped[str] = mapped_column(String(10), nullable=False, default="medio")
    notes: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_by_id: Mapped[int | None] = _user_fk()
    created_at: Mapped[datetime] = _created_at()
    updated_at: Mapped[datetime] = _updated_at()

    client: Mapped["Client"] = relationship(lazy="joined")
    property: Mapped["Property"] = relationship(lazy="joined")
    created_by: Mapped["User | None"] = relationship(lazy="joined")


class Visit(Base):
    """Visita de un cliente a una propiedad. `assigned_to` es el usuario que la hace: su agenda."""

    __tablename__ = "visits"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    client_id: Mapped[int] = _client_fk()
    property_id: Mapped[int] = _property_fk()
    assigned_to_id: Mapped[int | None] = _user_fk()
    created_by_id: Mapped[int | None] = _user_fk()
    scheduled_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, index=True)
    duration_minutes: Mapped[int] = mapped_column(Integer, nullable=False, default=60)
    status: Mapped[str] = mapped_column(String(20), nullable=False, default="programada", index=True)
    notes: Mapped[str | None] = mapped_column(Text, nullable=True)
    # Resultado de la visita, al cerrarla.
    feedback: Mapped[str | None] = mapped_column(Text, nullable=True)
    # Evento en Google Calendar: id y en el calendario de qué usuario está (puede no ser el
    # responsable actual si se reasignó y todavía no se movió).
    google_event_id: Mapped[str | None] = mapped_column(String(1024), nullable=True)
    google_event_owner_id: Mapped[int | None] = _user_fk()
    google_sync_error: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = _created_at()
    updated_at: Mapped[datetime] = _updated_at()

    client: Mapped["Client"] = relationship(lazy="joined")
    property: Mapped["Property"] = relationship(lazy="joined")
    assigned_to: Mapped["User | None"] = relationship(foreign_keys=[assigned_to_id], lazy="joined")
    created_by: Mapped["User | None"] = relationship(foreign_keys=[created_by_id], lazy="joined")


class Proposal(Base):
    """Propuesta (oferta) de un cliente por una propiedad."""

    __tablename__ = "proposals"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    client_id: Mapped[int] = _client_fk()
    property_id: Mapped[int] = _property_fk()
    amount: Mapped[float] = mapped_column(Float, nullable=False)
    currency: Mapped[str] = mapped_column(String(10), nullable=False, default="USD")
    status: Mapped[str] = mapped_column(String(20), nullable=False, default="pendiente", index=True)
    notes: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_by_id: Mapped[int | None] = _user_fk()
    created_at: Mapped[datetime] = _created_at()
    updated_at: Mapped[datetime] = _updated_at()

    client: Mapped["Client"] = relationship(lazy="joined")
    property: Mapped["Property"] = relationship(lazy="joined")
    created_by: Mapped["User | None"] = relationship(lazy="joined")


class Activity(Base):
    """Entrada del historial. Las automáticas las genera la API; las manuales, los usuarios.

    Cliente, propiedad y usuario quedan en null si se borran: el texto de `description` ya
    tiene los datos de ese momento, así el historial no se pierde.
    """

    __tablename__ = "activities"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    kind: Mapped[str] = mapped_column(String(30), nullable=False, index=True)
    description: Mapped[str] = mapped_column(Text, nullable=False)
    client_id: Mapped[int | None] = mapped_column(
        ForeignKey("clients.id", ondelete="SET NULL"), nullable=True, index=True
    )
    property_id: Mapped[int | None] = mapped_column(
        ForeignKey("properties.id", ondelete="SET NULL"), nullable=True, index=True
    )
    user_id: Mapped[int | None] = _user_fk()
    occurred_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False, index=True
    )
    # Solo la ven los admin: el historial de un cliente borrado (ya no se sabe de quién era).
    admin_only: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False, server_default=false())
    created_at: Mapped[datetime] = _created_at()

    client: Mapped["Client | None"] = relationship(lazy="joined")
    property: Mapped["Property | None"] = relationship(lazy="joined")
    user: Mapped["User | None"] = relationship(lazy="joined")
