"""Portales inmobiliarios (Zonaprop hoy; Argenprop cuando haya plan): la cuenta de la
inmobiliaria en cada portal, los avisos publicados desde el CRM y las consultas recibidas.

Las tablas son genéricas: sumar un portal es sumar su cliente de API, sin migrar la base."""

from datetime import datetime
from typing import TYPE_CHECKING, Any

from sqlalchemy import JSON, Boolean, DateTime, ForeignKey, Integer, String, Text, UniqueConstraint, false, func
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base

if TYPE_CHECKING:
    from app.models.client import Client
    from app.models.property import Property


class PortalAccount(Base):
    """Cuenta de la inmobiliaria en un portal. Una por portal."""

    __tablename__ = "portal_accounts"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    portal: Mapped[str] = mapped_column(String(20), nullable=False, unique=True)
    # Código con que el CRM identifica a la inmobiliaria ante el portal (lo elige el CRM).
    agency_code: Mapped[str] = mapped_column(String(80), nullable=False)
    contact_name: Mapped[str] = mapped_column(String(120), nullable=False)
    contact_email: Mapped[str] = mapped_column(String(255), nullable=False)
    contact_phone: Mapped[str] = mapped_column(String(30), nullable=False)
    default_plan: Mapped[str | None] = mapped_column(String(60), nullable=True)
    # La inmobiliaria autorizó al CRM en el portal (botón "Login" de Zonaprop).
    associated: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False, server_default=false())
    associated_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    # Hasta dónde se trajeron completas las consultas (cursor). Solo avanza al terminar una tanda.
    leads_synced_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    # Último intento de traer consultas (para no consultar a Zonaprop en cada pantalla).
    leads_checked_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    # Página por la que sigue una tanda que quedó a medias (0: no hay tanda pendiente).
    leads_next_page: Mapped[int] = mapped_column(Integer, nullable=False, default=0, server_default="0")
    last_error: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now(), nullable=False
    )


class PortalPublication(Base):
    """Aviso de una propiedad en un portal. Como mucho uno por propiedad y portal."""

    __tablename__ = "portal_publications"
    __table_args__ = (
        UniqueConstraint("property_id", "portal", name="uq_portal_publications_property_portal"),
        UniqueConstraint("portal", "listing_code", name="uq_portal_publications_portal_code"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    property_id: Mapped[int] = mapped_column(
        ForeignKey("properties.id", ondelete="CASCADE"), nullable=False, index=True
    )
    portal: Mapped[str] = mapped_column(String(20), nullable=False)
    # Código del aviso que elige el CRM (`crm-<id>`): con él se actualiza y se despublica.
    listing_code: Mapped[str] = mapped_column(String(60), nullable=False)
    # online | offline | procesando | error
    status: Mapped[str] = mapped_column(String(20), nullable=False, default="procesando")
    plan: Mapped[str] = mapped_column(String(60), nullable=False)
    # Título propio del aviso; vacío: se arma con tipo, operación, ambientes y ciudad.
    title: Mapped[str | None] = mapped_column(String(80), nullable=True)
    property_type_id: Mapped[str] = mapped_column(String(20), nullable=False)
    location_id: Mapped[str] = mapped_column(String(40), nullable=False)
    location_name: Mapped[str | None] = mapped_column(String(200), nullable=True)
    # Id del aviso en el portal (idAviso).
    portal_listing_id: Mapped[str | None] = mapped_column(String(40), nullable=True)
    # Errores, advertencias e información de la última respuesta del portal.
    messages: Mapped[list[dict[str, Any]]] = mapped_column(JSON, nullable=False, default=list)
    last_error: Mapped[str | None] = mapped_column(Text, nullable=True)
    # La propiedad cambió (datos o fotos) después del último envío al portal.
    outdated: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False, server_default=false())
    published_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    unpublished_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    synced_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    checked_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    created_by_id: Mapped[int | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL"), nullable=True, index=True
    )
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now(), nullable=False
    )

    property: Mapped["Property"] = relationship(lazy="joined")


class PortalLead(Base):
    """Consulta que llegó por un portal. Cada una entra una sola vez (portal + id externo)."""

    __tablename__ = "portal_leads"
    __table_args__ = (UniqueConstraint("portal", "external_id", name="uq_portal_leads_portal_external"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    portal: Mapped[str] = mapped_column(String(20), nullable=False)
    external_id: Mapped[str] = mapped_column(String(40), nullable=False)
    # Tipo de contacto del portal (consulta, que me llamen, agendar visita, WhatsApp...).
    contact_type: Mapped[int | None] = mapped_column(Integer, nullable=True)
    listing_code: Mapped[str | None] = mapped_column(String(60), nullable=True)
    property_id: Mapped[int | None] = mapped_column(
        ForeignKey("properties.id", ondelete="SET NULL"), nullable=True, index=True
    )
    client_id: Mapped[int | None] = mapped_column(
        ForeignKey("clients.id", ondelete="SET NULL"), nullable=True, index=True
    )
    name: Mapped[str] = mapped_column(String(160), nullable=False)
    email: Mapped[str | None] = mapped_column(String(255), nullable=True)
    phone: Mapped[str | None] = mapped_column(String(40), nullable=True)
    message: Mapped[str | None] = mapped_column(Text, nullable=True)
    received_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, index=True)
    payload: Mapped[dict[str, Any]] = mapped_column(JSON, nullable=False, default=dict)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), nullable=False)

    property: Mapped["Property | None"] = relationship(lazy="joined")
    client: Mapped["Client | None"] = relationship(lazy="joined")
