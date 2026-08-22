import type { Property, PropertyFilters, PropertyFormData, PropertyListResponse } from "@/types/property";

export const apiUrl = process.env.NEXT_PUBLIC_API_URL ?? process.env.API_URL ?? "http://localhost:8000";

function buildQuery(filters: Partial<PropertyFilters>) {
  const params = new URLSearchParams();

  if (filters.q) params.set("q", filters.q);
  if (filters.status) params.set("status", filters.status);
  if (filters.operation_type) params.set("operation_type", filters.operation_type);
  if (filters.property_type) params.set("property_type", filters.property_type);
  if (filters.page) params.set("page", String(filters.page));

  const query = params.toString();
  return query ? `?${query}` : "";
}

function appendIfPresent(formData: FormData, key: string, value: string) {
  const trimmed = value.trim();
  if (trimmed) {
    formData.append(key, trimmed);
  }
}

function toFormData(data: PropertyFormData) {
  const formData = new FormData();

  formData.append("title", data.title.trim());
  formData.append("address", data.address.trim());
  formData.append("city", data.city.trim() || "Buenos Aires");
  formData.append("operation_type", data.operation_type);
  formData.append("property_type", data.property_type);
  formData.append("status", data.status);
  formData.append("currency", data.currency);
  appendIfPresent(formData, "price", data.price);
  appendIfPresent(formData, "bedrooms", data.bedrooms);
  appendIfPresent(formData, "bathrooms", data.bathrooms);
  appendIfPresent(formData, "area_m2", data.area_m2);
  appendIfPresent(formData, "description", data.description);

  if (data.cover_image) {
    formData.append("cover_image", data.cover_image);
  }

  return formData;
}

export function propertyImageUrl(path: string | null) {
  if (!path) {
    return null;
  }

  return path.startsWith("http") ? path : `${apiUrl}${path}`;
}

export async function fetchProperties(filters: Partial<PropertyFilters> = {}): Promise<PropertyListResponse> {
  const response = await fetch(`${apiUrl}/api/properties${buildQuery(filters)}`, {
    cache: "no-store"
  });

  if (!response.ok) {
    throw new Error("No se pudieron cargar las propiedades");
  }

  return response.json();
}

export async function createProperty(data: PropertyFormData): Promise<Property> {
  const response = await fetch(`${apiUrl}/api/properties`, {
    method: "POST",
    body: toFormData(data)
  });

  if (!response.ok) {
    throw new Error("No se pudo crear la propiedad");
  }

  return response.json();
}

export async function updateProperty(id: number, data: PropertyFormData): Promise<Property> {
  const response = await fetch(`${apiUrl}/api/properties/${id}`, {
    method: "PATCH",
    body: toFormData(data)
  });

  if (!response.ok) {
    throw new Error("No se pudo actualizar la propiedad");
  }

  return response.json();
}

export async function deleteProperty(id: number): Promise<void> {
  const response = await fetch(`${apiUrl}/api/properties/${id}`, {
    method: "DELETE"
  });

  if (!response.ok) {
    throw new Error("No se pudo eliminar la propiedad");
  }
}
