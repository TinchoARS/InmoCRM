from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, ValidationInfo, field_validator, model_validator

OperationType = Literal["venta", "alquiler", "alquiler_temporal"]
PropertyType = Literal["departamento", "casa", "ph", "terreno", "local", "oficina"]
PropertyStatus = Literal["disponible", "reservada", "vendida", "alquilada", "pausada"]
Currency = Literal["USD", "ARS"]

# Estados posibles según la operación: una propiedad en venta no puede quedar "alquilada".
STATUS_BY_OPERATION: dict[str, tuple[str, ...]] = {
    "venta": ("disponible", "reservada", "vendida", "pausada"),
    "alquiler": ("disponible", "reservada", "alquilada", "pausada"),
    "alquiler_temporal": ("disponible", "reservada", "alquilada", "pausada"),
}


def status_error(operation_type: str, status: str) -> str | None:
    """Mensaje para el usuario si el estado no corresponde a la operación; None si está bien."""
    if status in STATUS_BY_OPERATION[operation_type]:
        return None
    return "Ese estado no corresponde al tipo de operación"


class PropertyBase(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)

    address: str = Field(min_length=1, max_length=180)
    city: str = Field(default="Buenos Aires", min_length=1, max_length=80)
    operation_type: OperationType
    property_type: PropertyType
    status: PropertyStatus = "disponible"
    price: float | None = Field(default=None, ge=0)
    currency: Currency = "USD"
    bedrooms: int | None = Field(default=None, ge=0, le=100)
    bathrooms: int | None = Field(default=None, ge=0, le=100)
    area_m2: float | None = Field(default=None, ge=0)
    covered_area_m2: float | None = Field(default=None, ge=0, le=1_000_000)
    rooms: int | None = Field(default=None, ge=0, le=100)
    garages: int | None = Field(default=None, ge=0, le=100)
    age_years: int | None = Field(default=None, ge=0, le=300)
    expenses: float | None = Field(default=None, ge=0)
    latitude: float | None = Field(default=None, ge=-90, le=90)
    longitude: float | None = Field(default=None, ge=-180, le=180)
    description: str | None = Field(default=None, max_length=10_000)


def coordinates_error(latitude: float | None, longitude: float | None) -> str | None:
    if (latitude is None) != (longitude is None):
        return "Cargá la latitud y la longitud juntas"
    return None


class PropertyCreate(PropertyBase):
    @model_validator(mode="after")
    def _coordinates_together(self) -> "PropertyCreate":
        if message := coordinates_error(self.latitude, self.longitude):
            raise ValueError(message)
        return self

    @field_validator("status")
    @classmethod
    def _status_matches_operation(cls, value: str, info: ValidationInfo) -> str:
        # operation_type se declara antes que status: si es inválido ya tiene su propio error.
        operation_type = info.data.get("operation_type")
        if operation_type and (message := status_error(operation_type, value)):
            raise ValueError(message)
        return value


class PropertyUpdate(BaseModel):
    """Actualización parcial: solo se modifican los campos enviados."""

    model_config = ConfigDict(str_strip_whitespace=True)

    address: str | None = Field(default=None, min_length=1, max_length=180)
    city: str | None = Field(default=None, min_length=1, max_length=80)
    operation_type: OperationType | None = None
    property_type: PropertyType | None = None
    status: PropertyStatus | None = None
    price: float | None = Field(default=None, ge=0)
    currency: Currency | None = None
    bedrooms: int | None = Field(default=None, ge=0, le=100)
    bathrooms: int | None = Field(default=None, ge=0, le=100)
    area_m2: float | None = Field(default=None, ge=0)
    covered_area_m2: float | None = Field(default=None, ge=0, le=1_000_000)
    rooms: int | None = Field(default=None, ge=0, le=100)
    garages: int | None = Field(default=None, ge=0, le=100)
    age_years: int | None = Field(default=None, ge=0, le=300)
    expenses: float | None = Field(default=None, ge=0)
    latitude: float | None = Field(default=None, ge=-90, le=90)
    longitude: float | None = Field(default=None, ge=-180, le=180)
    description: str | None = Field(default=None, max_length=10_000)


# Campos que no pueden quedar en null aunque PropertyUpdate los acepte como opcionales.
REQUIRED_PROPERTY_FIELDS = {"address", "city", "operation_type", "property_type", "status", "currency"}


class ImageUrls(BaseModel):
    original: str
    large: str
    thumb: str


class PropertyImageRead(BaseModel):
    id: int
    position: int
    width: int
    height: int
    size_bytes: int
    content_type: str
    urls: ImageUrls


class PropertyFields(BaseModel):
    """Campos de una propiedad al leerla. Sin los límites de escritura de `PropertyBase`, para que
    un dato guardado antes de un cambio de reglas no rompa el listado."""

    model_config = ConfigDict(from_attributes=True)

    address: str
    city: str
    operation_type: OperationType
    property_type: PropertyType
    status: PropertyStatus
    price: float | None
    currency: Currency
    bedrooms: int | None
    bathrooms: int | None
    area_m2: float | None
    covered_area_m2: float | None
    rooms: int | None
    garages: int | None
    age_years: int | None
    expenses: float | None
    latitude: float | None
    longitude: float | None
    description: str | None


class PropertyOwner(BaseModel):
    """Usuario que cargó la propiedad."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str


class PropertySummary(PropertyFields):
    """Fila del listado: solo la portada para no cargar toda la galería."""

    id: int
    created_by: PropertyOwner | None
    cover: PropertyImageRead | None
    image_count: int
    created_at: datetime
    updated_at: datetime
    # Si el usuario de la sesión la puede editar (datos y galería): quien la cargó o un admin.
    can_edit: bool = False


class PropertyOwnerClient(BaseModel):
    """Cliente propietario de la propiedad."""

    id: int
    name: str
    phone: str


class PropertyRead(PropertySummary):
    images: list[PropertyImageRead]
    # Null si no tiene propietario cargado o si es un cliente que el usuario no ve.
    owner_client: PropertyOwnerClient | None = None


class PropertyListResponse(BaseModel):
    items: list[PropertySummary]
    total: int
    page: int
    page_size: int


class ImageOrderRequest(BaseModel):
    image_ids: list[int] = Field(min_length=1)
