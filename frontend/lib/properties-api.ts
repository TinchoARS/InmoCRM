import { apiRequest, uploadWithProgress } from "@/lib/http";
import type {
  PropertyDetail,
  PropertyFilters,
  PropertyFormData,
  PropertyImage,
  PropertyListResponse,
  PropertyPayload
} from "@/types/property";

function buildQuery(filters: Partial<PropertyFilters>) {
  const params = new URLSearchParams();

  if (filters.q) params.set("q", filters.q);
  if (filters.status) params.set("status", filters.status);
  if (filters.operation_type) params.set("operation_type", filters.operation_type);
  if (filters.property_type) params.set("property_type", filters.property_type);
  for (const key of ["bedrooms_min", "bathrooms_min", "area_min", "area_max", "created_by"] as const) {
    const value = filters[key]?.trim().replace(",", ".");
    if (value && Number.isFinite(Number(value))) params.set(key, value);
  }
  if (filters.page) params.set("page", String(filters.page));

  const query = params.toString();
  return query ? `?${query}` : "";
}

function toNumber(value: string): number | null {
  const normalized = value.trim().replace(",", ".");
  if (!normalized) return null;
  const parsed = Number(normalized);
  return Number.isFinite(parsed) ? parsed : null;
}

function toInteger(value: string): number | null {
  const parsed = toNumber(value);
  return parsed === null ? null : Math.trunc(parsed);
}

/** Convierte el estado del formulario al body JSON que espera la API. */
export function toPropertyPayload(data: PropertyFormData): PropertyPayload {
  return {
    address: data.address.trim(),
    city: data.city.trim() || "Buenos Aires",
    operation_type: data.operation_type,
    property_type: data.property_type,
    status: data.status,
    price: toNumber(data.price),
    currency: data.currency,
    bedrooms: toInteger(data.bedrooms),
    bathrooms: toInteger(data.bathrooms),
    area_m2: toNumber(data.area_m2),
    covered_area_m2: toNumber(data.covered_area_m2),
    rooms: toInteger(data.rooms),
    garages: toInteger(data.garages),
    age_years: toInteger(data.age_years),
    expenses: toNumber(data.expenses),
    latitude: toNumber(data.latitude),
    longitude: toNumber(data.longitude),
    description: data.description.trim() || null
  };
}

// --- Propiedades -------------------------------------------------------------

export function fetchProperties(filters: Partial<PropertyFilters> = {}): Promise<PropertyListResponse> {
  return apiRequest(`/properties${buildQuery(filters)}`, {}, "No se pudieron cargar las propiedades");
}

export function fetchProperty(id: number): Promise<PropertyDetail> {
  return apiRequest(`/properties/${id}`, {}, "No se pudo cargar la propiedad");
}

export function createProperty(data: PropertyFormData): Promise<PropertyDetail> {
  return apiRequest(
    "/properties",
    { method: "POST", json: toPropertyPayload(data) },
    "No se pudo crear la propiedad"
  );
}

export function updateProperty(id: number, data: PropertyFormData): Promise<PropertyDetail> {
  return apiRequest(
    `/properties/${id}`,
    { method: "PATCH", json: toPropertyPayload(data) },
    "No se pudo actualizar la propiedad"
  );
}

/** Solo admin (un empleado recibe 403). */
export function deleteProperty(id: number): Promise<void> {
  return apiRequest(`/properties/${id}`, { method: "DELETE" }, "No se pudo eliminar la propiedad");
}

// --- Galería ------------------------------------------------------------------

/**
 * Sube una o más fotos (máx. 20 por vez, 25 MB cada una). Si una falla no se guarda ninguna.
 * Devuelve la galería completa ordenada.
 */
export function uploadPropertyImages(
  propertyId: number,
  files: File[],
  onProgress?: (fraction: number) => void
) {
  const formData = new FormData();
  for (const file of files) formData.append("files", file, file.name);
  return uploadWithProgress<PropertyImage[]>(`/properties/${propertyId}/images`, formData, onProgress);
}

/** Recibe todos los ids en el nuevo orden; el primero queda como portada. */
export function reorderPropertyImages(propertyId: number, imageIds: number[]): Promise<PropertyImage[]> {
  return apiRequest(
    `/properties/${propertyId}/images/order`,
    { method: "PUT", json: { image_ids: imageIds } },
    "No se pudo guardar el orden"
  );
}

export function setPropertyCover(propertyId: number, imageId: number): Promise<PropertyImage[]> {
  return apiRequest(
    `/properties/${propertyId}/images/${imageId}/cover`,
    { method: "POST" },
    "No se pudo cambiar la portada"
  );
}

export function deletePropertyImage(propertyId: number, imageId: number): Promise<void> {
  return apiRequest(
    `/properties/${propertyId}/images/${imageId}`,
    { method: "DELETE" },
    "No se pudo borrar la foto"
  );
}
