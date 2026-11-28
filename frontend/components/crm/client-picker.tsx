"use client";

import { fetchClients } from "@/lib/clients-api";
import { clientFullName } from "@/types/client";
import type { ClientRef } from "@/types/crm";
import { SearchPicker } from "./search-picker";

async function searchClients(q: string): Promise<ClientRef[]> {
  const { items } = await fetchClients({ q });
  return items.map(client => ({
    id: client.id, name: clientFullName(client), phone: client.phone
  }));
}

export function ClientPicker({ value, onChange, error }: {
  value: ClientRef | null;
  onChange: (client: ClientRef | null) => void;
  error?: string;
}) {
  return <SearchPicker label="Cliente" placeholder="Nombre, email o teléfono" value={value}
    onChange={onChange} search={searchClients} error={error}
    render={client => <span className="min-w-0 [overflow-wrap:anywhere]">
      <span className="block">{client.name}</span>
      {client.phone && <span className="block text-sm text-stone-400">{client.phone}</span>}
    </span>} />;
}
