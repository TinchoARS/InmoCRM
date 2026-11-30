import { apiRequest } from "@/lib/http";
import type { Client, ClientFilters, ClientFormData, ClientListResponse } from "@/types/client";

function buildQuery(filters: Partial<ClientFilters>) {
  const params = new URLSearchParams();

  if (filters.q) params.set("q", filters.q);
  if (filters.status) params.set("status", filters.status);
  if (filters.client_type) params.set("client_type", filters.client_type);
  if (filters.source) params.set("source", filters.source);
  if (filters.scope && filters.scope !== "mine") params.set("scope", filters.scope);
  if (filters.page) params.set("page", String(filters.page));

  const query = params.toString();
  return query ? `?${query}` : "";
}

function toPayload(data: ClientFormData) {
  return {
    first_name: data.first_name.trim(),
    last_name: data.last_name.trim(),
    email: data.email.trim() || null,
    phone: data.phone.trim(),
    client_type: data.client_type,
    status: data.status,
    source: data.source,
    notes: data.notes.trim() || null,
    // Lista completa de propiedades del propietario; en otro tipo se envía vacía.
    property_ids: data.client_type === "propietario" ? data.owned_properties.map(item => item.id) : []
  };
}

export function fetchClients(filters: Partial<ClientFilters> = {}): Promise<ClientListResponse> {
  return apiRequest(`/clients${buildQuery(filters)}`, {}, "No se pudieron cargar los clientes");
}

export function fetchClient(id: number): Promise<Client> {
  return apiRequest(`/clients/${id}`, {}, "No se pudo cargar el cliente");
}

export function createClient(data: ClientFormData): Promise<Client> {
  return apiRequest("/clients", { method: "POST", json: toPayload(data) }, "No se pudo crear el cliente");
}

export function updateClient(id: number, data: ClientFormData): Promise<Client> {
  return apiRequest(
    `/clients/${id}`,
    { method: "PATCH", json: toPayload(data) },
    "No se pudo actualizar el cliente"
  );
}

/** Comparte el cliente: lista completa de compañeros ([] deja de compartir). Solo el dueño o un admin. */
/** Pasa el cliente a otro usuario. Solo admin (si no: 403); usuario inexistente o desactivado: 422 en owner_id. */
export function reassignClientOwner(id: number, ownerId: number): Promise<Client> {
  return apiRequest(
    `/clients/${id}`,
    { method: "PATCH", json: { owner_id: ownerId } },
    "No se pudo cambiar el dueño del cliente"
  );
}

export function updateClientShares(id: number, userIds: number[]): Promise<Client> {
  return apiRequest(
    `/clients/${id}/shares`,
    { method: "PUT", json: { user_ids: userIds } },
    "No se pudo compartir el cliente"
  );
}

/** Solo el dueño o un admin (los demás reciben 403). */
export function deleteClient(id: number): Promise<void> {
  return apiRequest(`/clients/${id}`, { method: "DELETE" }, "No se pudo eliminar el cliente");
}
