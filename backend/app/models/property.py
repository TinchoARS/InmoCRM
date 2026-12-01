from datetime import datetime
from typing import TYPE_CHECKING

from sqlalchemy import DateTime, Float, ForeignKey, Integer, String, Text, func
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base

if TYPE_CHECKING:
    from app.models.user import User


class Property(Base):
    __tablename__ = "properties"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    address: Mapped[str] = mapped_column(String(180), nullable=False, index=True)
    city: Mapped[str] = mapped_column(String(80), nullable=False, default="Buenos Aires", index=True)
    operation_type: Mapped[str] = mapped_column(String(30), nullable=False, index=True)
    property_type: Mapped[str] = mapped_column(String(30), nullable=False, index=True)
    status: Mapped[str] = mapped_column(String(30), nullable=False, default="disponible", index=True)
    price: Mapped[float | None] = mapped_column(Float, nullable=True)
    currency: Mapped[str] = mapped_column(String(10), nullable=False, default="USD")
    bedrooms: Mapped[int | None] = mapped_column(Integer, nullable=True)
    bathrooms: Mapped[int | None] = mapped_column(Integer, nullable=True)
    # Superficie total; la cubierta va aparte.
    area_m2: Mapped[float | None] = mapped_column(Float, nullable=True)
    covered_area_m2: Mapped[float | None] = mapped_column(Float, nullable=True)
    # Ambientes (como se cuentan en Argentina: living y dormitorios, sin baños ni cocina).
    rooms: Mapped[int | None] = mapped_column(Integer, nullable=True)
    garages: Mapped[int | None] = mapped_column(Integer, nullable=True)
    # Antigüedad en años; 0 = a estrenar.
    age_years: Mapped[int | None] = mapped_column(Integer, nullable=True)
    # Expensas mensuales, en pesos.
    expenses: Mapped[float | None] = mapped_column(Float, nullable=True)
    latitude: Mapped[float | None] = mapped_column(Float, nullable=True)
    longitude: Mapped[float | None] = mapped_column(Float, nullable=True)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    # Quién cargó la propiedad. Si se borra el usuario queda en null (la propiedad no se pierde).
    created_by_id: Mapped[int | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL"), nullable=True, index=True
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now(), nullable=False
    )

    # Propietario: un cliente de tipo "propietario". Si se borra el cliente queda en null.
    owner_client_id: Mapped[int | None] = mapped_column(
        ForeignKey("clients.id", ondelete="SET NULL"), nullable=True, index=True
    )

    created_by: Mapped["User | None"] = relationship(lazy="joined")
    owner_client = relationship("Client", lazy="joined", back_populates="owned_properties")

    # La portada es la imagen con menor `position`.
    images: Mapped[list["PropertyImage"]] = relationship(
        back_populates="property",
        order_by="PropertyImage.position",
        cascade="all, delete-orphan",
        lazy="selectin",
    )


class PropertyImage(Base):
    __tablename__ = "property_images"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    property_id: Mapped[int] = mapped_column(
        ForeignKey("properties.id", ondelete="CASCADE"), nullable=False, index=True
    )
    position: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    # Claves en el storage (disco local o bucket R2), no URLs: la URL se arma al responder.
    original_key: Mapped[str] = mapped_column(String(300), nullable=False)
    large_key: Mapped[str] = mapped_column(String(300), nullable=False)
    thumb_key: Mapped[str] = mapped_column(String(300), nullable=False)
    content_type: Mapped[str] = mapped_column(String(50), nullable=False)
    size_bytes: Mapped[int] = mapped_column(Integer, nullable=False)
    width: Mapped[int] = mapped_column(Integer, nullable=False)
    height: Mapped[int] = mapped_column(Integer, nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )

    property: Mapped[Property] = relationship(back_populates="images")

    def storage_keys(self) -> list[str]:
        return [self.original_key, self.large_key, self.thumb_key]
