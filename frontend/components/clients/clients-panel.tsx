"use client";

import { useCallback, useEffect, useState } from "react";
import { Pencil, Plus, Search, Trash2 } from "lucide-react";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Select } from "@/components/ui/select";
import { ClientFormDialog } from "@/components/clients/client-form-dialog";
import { createClient, deleteClient, fetchClients, updateClient } from "@/lib/clients-api";
import type { Client, ClientFilters, ClientFormData } from "@/types/client";
import {
  CLIENT_SOURCE_LABELS,
  CLIENT_STATUS_LABELS,
  CLIENT_TYPE_LABELS
} from "@/types/client";

const DEFAULT_FILTERS: ClientFilters = {
  q: "",
  status: "",
  client_type: "",
  source: "",
  page: 1
};

export function ClientsPanel() {
  const [filters, setFilters] = useState<ClientFilters>(DEFAULT_FILTERS);
  const [debouncedQuery, setDebouncedQuery] = useState("");
  const [clients, setClients] = useState<Client[]>([]);
  const [total, setTotal] = useState(0);
  const [loading, setLoading] = useState(true);
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [dialogOpen, setDialogOpen] = useState(false);
  const [editingClient, setEditingClient] = useState<Client | null>(null);

  useEffect(() => {
    const timeout = window.setTimeout(() => {
      setDebouncedQuery(filters.q);
      setFilters((current) => ({ ...current, page: 1 }));
    }, 300);

    return () => window.clearTimeout(timeout);
  }, [filters.q]);

  const loadClients = useCallback(async () => {
    setLoading(true);
    setError(null);

    try {
      const response = await fetchClients({
        q: debouncedQuery || undefined,
        status: filters.status || undefined,
        client_type: filters.client_type || undefined,
        source: filters.source || undefined,
        page: filters.page
      });
      setClients(response.items);
      setTotal(response.total);
    } catch {
      setError("No se pudieron cargar los clientes.");
      setClients([]);
      setTotal(0);
    } finally {
      setLoading(false);
    }
  }, [debouncedQuery, filters.client_type, filters.page, filters.source, filters.status]);

  useEffect(() => {
    void loadClients();
  }, [loadClients]);

  const totalPages = Math.max(1, Math.ceil(total / 20));

  function openCreateDialog() {
    setEditingClient(null);
    setDialogOpen(true);
  }

  function openEditDialog(client: Client) {
    setEditingClient(client);
    setDialogOpen(true);
  }

  async function handleSave(data: ClientFormData) {
    setSaving(true);

    try {
      if (editingClient) {
        await updateClient(editingClient.id, data);
      } else {
        await createClient(data);
      }

      await loadClients();
    } finally {
      setSaving(false);
    }
  }

  async function handleDelete(client: Client) {
    const fullName = `${client.first_name} ${client.last_name}`.trim();
    const confirmed = window.confirm(`¿Eliminar a ${fullName}?`);

    if (!confirmed) {
      return;
    }

    try {
      await deleteClient(client.id);
      await loadClients();
    } catch {
      setError("No se pudo eliminar el cliente.");
    }
  }

  return (
    <>
      <section className="flex flex-wrap items-start justify-between gap-4">
        <div>
          <p className="text-xs uppercase tracking-[0.28em] text-stone-400">Semana 2</p>
          <h1 className="mt-2 text-4xl font-semibold">Clientes</h1>
          <p className="mt-2 max-w-2xl text-sm leading-6 text-stone-400">
            Alta, edición, búsqueda y filtros operativos para el seguimiento comercial.
          </p>
        </div>

        <Button onClick={openCreateDialog} className="gap-2">
          <Plus size={16} /> Nuevo cliente
        </Button>
      </section>

      <section className="rounded-[28px] border border-white/10 bg-white/5 p-5 shadow-soft">
        <div className="grid gap-4 lg:grid-cols-[1.4fr_repeat(3,minmax(0,1fr))]">
          <label className="grid gap-2 text-sm text-stone-300">
            Buscar
            <div className="relative">
              <Search className="pointer-events-none absolute left-4 top-1/2 -translate-y-1/2 text-stone-500" size={16} />
              <Input
                value={filters.q}
                onChange={(event) => setFilters((current) => ({ ...current, q: event.target.value }))}
                placeholder="Nombre, email o teléfono"
                className="pl-11"
              />
            </div>
          </label>

          <label className="grid gap-2 text-sm text-stone-300">
            Estado
            <Select
              value={filters.status}
              onChange={(event) =>
                setFilters((current) => ({
                  ...current,
                  status: event.target.value as ClientFilters["status"],
                  page: 1
                }))
              }
            >
              <option value="">Todos</option>
              {Object.entries(CLIENT_STATUS_LABELS).map(([value, label]) => (
                <option key={value} value={value}>
                  {label}
                </option>
              ))}
            </Select>
          </label>

          <label className="grid gap-2 text-sm text-stone-300">
            Tipo
            <Select
              value={filters.client_type}
              onChange={(event) =>
                setFilters((current) => ({
                  ...current,
                  client_type: event.target.value as ClientFilters["client_type"],
                  page: 1
                }))
              }
            >
              <option value="">Todos</option>
              {Object.entries(CLIENT_TYPE_LABELS).map(([value, label]) => (
                <option key={value} value={value}>
                  {label}
                </option>
              ))}
            </Select>
          </label>

          <label className="grid gap-2 text-sm text-stone-300">
            Origen
            <Select
              value={filters.source}
              onChange={(event) =>
                setFilters((current) => ({
                  ...current,
                  source: event.target.value as ClientFilters["source"],
                  page: 1
                }))
              }
            >
              <option value="">Todos</option>
              {Object.entries(CLIENT_SOURCE_LABELS).map(([value, label]) => (
                <option key={value} value={value}>
                  {label}
                </option>
              ))}
            </Select>
          </label>
        </div>
      </section>

      <section className="overflow-hidden rounded-[28px] border border-white/10 bg-white/5 shadow-soft">
        {error ? <p className="border-b border-white/10 px-5 py-4 text-sm text-red-300">{error}</p> : null}

        <div className="overflow-x-auto">
          <table className="min-w-full text-left text-sm">
            <thead className="border-b border-white/10 text-stone-400">
              <tr>
                <th className="px-5 py-4 font-medium">Cliente</th>
                <th className="px-5 py-4 font-medium">Contacto</th>
                <th className="px-5 py-4 font-medium">Tipo</th>
                <th className="px-5 py-4 font-medium">Estado</th>
                <th className="px-5 py-4 font-medium">Origen</th>
                <th className="px-5 py-4 font-medium">Acciones</th>
              </tr>
            </thead>
            <tbody>
              {loading ? (
                <tr>
                  <td colSpan={6} className="px-5 py-10 text-center text-stone-400">
                    Cargando clientes...
                  </td>
                </tr>
              ) : clients.length === 0 ? (
                <tr>
                  <td colSpan={6} className="px-5 py-10 text-center text-stone-400">
                    No hay clientes para mostrar con los filtros actuales.
                  </td>
                </tr>
              ) : (
                clients.map((client) => (
                  <tr key={client.id} className="border-b border-white/5 last:border-b-0">
                    <td className="px-5 py-4">
                      <p className="font-medium">
                        {client.first_name} {client.last_name}
                      </p>
                      {client.notes ? (
                        <p className="mt-1 max-w-xs truncate text-xs text-stone-500">{client.notes}</p>
                      ) : null}
                    </td>
                    <td className="px-5 py-4">
                      <p>{client.phone}</p>
                      <p className="mt-1 text-stone-400">{client.email ?? "Sin email"}</p>
                    </td>
                    <td className="px-5 py-4">{CLIENT_TYPE_LABELS[client.client_type]}</td>
                    <td className="px-5 py-4">
                      <Badge>{CLIENT_STATUS_LABELS[client.status]}</Badge>
                    </td>
                    <td className="px-5 py-4">{CLIENT_SOURCE_LABELS[client.source]}</td>
                    <td className="px-5 py-4">
                      <div className="flex gap-2">
                        <Button variant="ghost" className="px-3 py-2" onClick={() => openEditDialog(client)}>
                          <Pencil size={16} />
                        </Button>
                        <Button variant="ghost" className="px-3 py-2" onClick={() => void handleDelete(client)}>
                          <Trash2 size={16} />
                        </Button>
                      </div>
                    </td>
                  </tr>
                ))
              )}
            </tbody>
          </table>
        </div>

        <div className="flex flex-wrap items-center justify-between gap-3 border-t border-white/10 px-5 py-4 text-sm text-stone-400">
          <p>
            {total} cliente{total === 1 ? "" : "s"} encontrados
          </p>
          <div className="flex items-center gap-3">
            <Button
              variant="secondary"
              disabled={filters.page <= 1 || loading}
              onClick={() => setFilters((current) => ({ ...current, page: current.page - 1 }))}
            >
              Anterior
            </Button>
            <span>
              Página {filters.page} de {totalPages}
            </span>
            <Button
              variant="secondary"
              disabled={filters.page >= totalPages || loading}
              onClick={() => setFilters((current) => ({ ...current, page: current.page + 1 }))}
            >
              Siguiente
            </Button>
          </div>
        </div>
      </section>

      <ClientFormDialog
        open={dialogOpen}
        title={editingClient ? "Editar cliente" : "Nuevo cliente"}
        initialData={editingClient}
        loading={saving}
        onClose={() => setDialogOpen(false)}
        onSubmit={handleSave}
      />
    </>
  );
}
