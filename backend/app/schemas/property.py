from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field


PROPERTY_OPERATION_TYPES = ("venta", "alquiler", "alquiler_temporal")
PROPERTY_TYPES = ("departamento", "casa", "ph", "terreno", "local", "oficina")
PROPERTY_STATUSES = ("disponible", "reservada", "vendida", "alquilada", "pausada")
CURRENCIES = ("USD", "ARS")


class PropertyBase(BaseModel):
    title: str = Field(min_length=1, max_length=160)
    address: str = Field(min_length=1, max_length=180)
    city: str = Field(default="Buenos Aires", min_length=1, max_length=80)
    operation_type: str = Field(pattern="^(venta|alquiler|alquiler_temporal)$")
    property_type: str = Field(pattern="^(departamento|casa|ph|terreno|local|oficina)$")
    status: str = Field(default="disponible", pattern="^(disponible|reservada|vendida|alquilada|pausada)$")
    price: float | None = Field(default=None, ge=0)
    currency: str = Field(default="USD", pattern="^(USD|ARS)$")
    bedrooms: int | None = Field(default=None, ge=0)
    bathrooms: int | None = Field(default=None, ge=0)
    area_m2: float | None = Field(default=None, ge=0)
    description: str | None = None


class PropertyCreate(PropertyBase):
    pass


class PropertyUpdate(BaseModel):
    title: str | None = Field(default=None, min_length=1, max_length=160)
    address: str | None = Field(default=None, min_length=1, max_length=180)
    city: str | None = Field(default=None, min_length=1, max_length=80)
    operation_type: str | None = Field(default=None, pattern="^(venta|alquiler|alquiler_temporal)$")
    property_type: str | None = Field(default=None, pattern="^(departamento|casa|ph|terreno|local|oficina)$")
    status: str | None = Field(default=None, pattern="^(disponible|reservada|vendida|alquilada|pausada)$")
    price: float | None = Field(default=None, ge=0)
    currency: str | None = Field(default=None, pattern="^(USD|ARS)$")
    bedrooms: int | None = Field(default=None, ge=0)
    bathrooms: int | None = Field(default=None, ge=0)
    area_m2: float | None = Field(default=None, ge=0)
    description: str | None = None


class PropertyRead(PropertyBase):
    model_config = ConfigDict(from_attributes=True)

    id: int
    cover_image_url: str | None
    created_at: datetime
    updated_at: datetime


class PropertyListResponse(BaseModel):
    items: list[PropertyRead]
    total: int
    page: int
    page_size: int
