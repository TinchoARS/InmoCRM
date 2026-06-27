import type { Client, ClientFilters, ClientFormData, ClientListResponse } from "@/types/client";

const apiUrl = process.env.NEXT_PUBLIC_API_URL ?? process.env.API_URL ?? "http://localhost:8000";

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

export async function fetchClients(filters: Partial<ClientFilters> = {}): Promise<ClientListResponse> {
  const response = await fetch(`${apiUrl}/api/clients${buildQuery(filters)}`, {
    cache: "no-store"
  });

  if (!response.ok) {
    throw new Error("No se pudieron cargar los clientes");
  }

  return response.json();
}

export async function createClient(data: ClientFormData): Promise<Client> {
  const response = await fetch(`${apiUrl}/api/clients`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(toPayload(data))
  });

  if (!response.ok) {
    throw new Error("No se pudo crear el cliente");
  }

  return response.json();
}

export async function updateClient(id: number, data: ClientFormData): Promise<Client> {
  const response = await fetch(`${apiUrl}/api/clients/${id}`, {
    method: "PATCH",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(toPayload(data))
  });

  if (!response.ok) {
    throw new Error("No se pudo actualizar el cliente");
  }

  return response.json();
}

export async function deleteClient(id: number): Promise<void> {
  const response = await fetch(`${apiUrl}/api/clients/${id}`, {
    method: "DELETE"
  });

  if (!response.ok) {
    throw new Error("No se pudo eliminar el cliente");
  }
}
