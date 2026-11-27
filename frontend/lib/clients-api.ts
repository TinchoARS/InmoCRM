import { apiRequest } from "@/lib/http";
import type { Client, ClientFilters, ClientFormData, ClientListResponse } from "@/types/client";

function buildQuery(filters: Partial<ClientFilters>) {
  const params = new URLSearchParams();

  if (filters.q) params.set("q", filters.q);
  if (filters.status) params.set("status", filters.status);
  if (filters.client_type) params.set("client_type", filters.client_type);
  if (filters.source) params.set("source", filters.source);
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
    notes: data.notes.trim() || null
  };
}

export function fetchClients(filters: Partial<ClientFilters> = {}): Promise<ClientListResponse> {
  return apiRequest(`/clients${buildQuery(filters)}`, {}, "No se pudieron cargar los clientes");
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

/** Solo admin (un empleado recibe 403). */
export function deleteClient(id: number): Promise<void> {
  return apiRequest(`/clients/${id}`, { method: "DELETE" }, "No se pudo eliminar el cliente");
}
