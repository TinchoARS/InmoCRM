"use client";

import { useEffect, useRef, useState } from "react";
import Link from "next/link";
import { ChevronDown, ChevronLeft, ChevronRight, Mail, MessageCircle, Pencil, Phone, Plus, Search, Trash2 } from "lucide-react";
import { useCurrentUser } from "@/components/current-user";
import { DeleteConfirmation } from "@/components/properties/delete-confirmation";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { Select } from "@/components/ui/select";
import { createClient, deleteClient, fetchClients, updateClient } from "@/lib/clients-api";
import { ApiError } from "@/lib/http";
import { syncZonapropLeads } from "@/lib/portals-api";
import {
  CLIENT_SOURCE_LABELS,
  CLIENT_STATUS_LABELS,
  CLIENT_TYPE_LABELS,
  canManageClient,
  clientFullName,
  type Client,
  type ClientFilters,
  type ClientListResponse
} from "@/types/client";
import { ClientFormDialog } from "./client-form-dialog";

const DEFAULT_FILTERS: ClientFilters = { q: "", status: "", client_type: "", source: "", scope: "mine", page: 1 };
const TYPE_FILTERS = [
  ["", "Todos"], ["comprador", "Compradores"], ["inquilino", "Inquilinos"], ["propietario", "Propietarios"]
] as const;
const SCOPE_FILTERS = [["mine", "Mis clientes"], ["all", "Todos"]] as const;
const segmentClass = "min-h-11 min-w-0 rounded-lg px-1 text-sm text-secondary hover:bg-hover aria-pressed:bg-selected aria-pressed:font-semibold aria-pressed:text-brand-strong";
const statusColors: Record<Client["status"], string> = {
  prospecto: "bg-honey-soft text-honey",
  activo: "bg-success-soft text-success",
  inactivo: "bg-muted text-copy",
  cerrado: "bg-ocean-soft text-ocean"
};
const FILTER_FIELDS = [
  { name: "status", label: "Estado", options: CLIENT_STATUS_LABELS },
  { name: "source", label: "Origen", options: CLIENT_SOURCE_LABELS }
] as const;

function ClientCard({ client, isOwn, onEdit, onDelete }: {
  client: Client;
  isOwn: boolean;
  onEdit: () => void;
  onDelete?: () => void;
}) {
  const digits = client.phone.replace(/\D/g, "");
  const phoneNumber = client.phone.trim().startsWith("+") ? `+${digits}` : digits;
  const contactClassName = "flex min-h-11 min-w-0 items-center justify-center rounded-xl text-sm hover:bg-hover max-sm:size-11 max-sm:shrink-0 max-sm:border max-sm:border-edge max-sm:bg-surface sm:justify-start sm:gap-2 sm:px-2";

  return (
    <Card className="flex min-w-0 flex-col gap-2 p-3.5 sm:gap-3 sm:p-4">
      <div className="grid grid-cols-[auto_minmax(0,1fr)] items-center gap-x-2.5 md:flex md:gap-2.5">
        <span aria-hidden="true" className="grid size-10 shrink-0 place-items-center rounded-xl bg-forest-soft text-sm font-bold uppercase text-forest">
          {client.first_name.charAt(0)}{client.last_name.charAt(0)}
        </span>
        <h2 className="min-w-0 flex-1 text-base font-semibold [overflow-wrap:anywhere] sm:text-lg">
          <Link href={`/dashboard/clientes/${client.id}`} className="inline-flex min-h-11 items-center rounded-xl hover:underline">
            <span className="min-w-0">{clientFullName(client)}</span>
          </Link>
        </h2>
        <Badge className={`col-start-2 justify-self-start md:shrink-0 ${statusColors[client.status]}`}>{CLIENT_STATUS_LABELS[client.status]}</Badge>
      </div>
      <p className="text-sm text-secondary">
        {CLIENT_TYPE_LABELS[client.client_type]} · Origen: {CLIENT_SOURCE_LABELS[client.source]}
      </p>
      <div className="flex flex-wrap items-center gap-x-3 gap-y-1 text-sm text-secondary [overflow-wrap:anywhere]">
        {!isOwn && client.owner && <span>De: {client.owner.name}</span>}
        {client.shared_with.length > 0 && <Badge>Compartido</Badge>}
        {client.client_type === "propietario" && (
          <span>{client.owned_properties.length} {client.owned_properties.length === 1 ? "propiedad" : "propiedades"}</span>
        )}
      </div>

      <div className="flex flex-wrap items-center gap-2 sm:contents">
        <div className="contents sm:grid sm:gap-1">
          <div className="contents sm:flex sm:flex-wrap sm:items-center sm:gap-x-2">
            {digits ? (
              <a href={`tel:${phoneNumber}`} aria-label={`Llamar al ${client.phone}`} className={`${contactClassName} text-copy`}>
                <Phone size={16} aria-hidden="true" className="shrink-0" />
                <span className="hidden [overflow-wrap:anywhere] sm:inline">{client.phone}</span>
              </a>
            ) : (
              <p className="order-last min-w-0 basis-full text-sm text-secondary [overflow-wrap:anywhere] sm:order-none sm:basis-auto sm:px-2">{client.phone || "Sin teléfono"}</p>
            )}
            {digits && client.phone.trim().startsWith("+") && (
              <a href={`https://wa.me/${digits}`} target="_blank" rel="noopener noreferrer" aria-label="WhatsApp"
                className={`${contactClassName} text-success sm:border sm:border-line`}>
                <MessageCircle size={16} aria-hidden="true" className="shrink-0" />
                <span className="hidden sm:inline">WhatsApp</span>
              </a>
            )}
          </div>
          {client.email && (
            <a href={`mailto:${client.email}`} aria-label={`Enviar email a ${client.email}`} className={`${contactClassName} text-copy`}>
              <Mail size={16} aria-hidden="true" className="shrink-0" />
              <span className="hidden [overflow-wrap:anywhere] sm:inline">{client.email}</span>
            </a>
          )}
        </div>
        <div className="contents sm:order-last sm:mt-auto sm:flex sm:flex-wrap sm:gap-2 sm:border-t sm:border-line sm:pt-3">
          <Button type="button" variant="secondary" aria-label="Editar" className="min-h-11 min-w-11 gap-2 px-2 max-sm:size-11 sm:px-4" onClick={onEdit}>
            <Pencil size={16} aria-hidden="true" /> <span className="hidden sm:inline">Editar</span>
          </Button>
          {onDelete && (
            <Button type="button" variant="ghost" aria-label="Eliminar" className="min-h-11 min-w-11 gap-2 px-2 text-danger max-sm:size-11 max-sm:border max-sm:border-edge max-sm:bg-surface sm:px-4" onClick={onDelete}>
              <Trash2 size={16} aria-hidden="true" /> <span className="hidden sm:inline">Eliminar</span>
            </Button>
          )}
        </div>
      </div>

      {client.notes && <p className="line-clamp-2 text-sm text-secondary [overflow-wrap:anywhere]">{client.notes}</p>}
    </Card>
  );
}

export function ClientsPanel() {
  const currentUser = useCurrentUser();
  const [query, setQuery] = useState("");
  const [filters, setFilters] = useState(DEFAULT_FILTERS);
  const [filtersExpanded, setFiltersExpanded] = useState(false);
  const [result, setResult] = useState<ClientListResponse | null>(null);
  const [error, setError] = useState("");
  const [attempt, setAttempt] = useState(0);
  const [formClient, setFormClient] = useState<Client | null>();
  const [deletingClient, setDeletingClient] = useState<Client | null>(null);
  const leadSync = useRef<ReturnType<typeof syncZonapropLeads> | null>(null);

  useEffect(() => {
    let active = true;
    leadSync.current ??= syncZonapropLeads();
    void leadSync.current.then(({ imported }) => {
      if (active && imported > 0) setAttempt(current => current + 1);
    }).catch(() => {});
    return () => { active = false; };
  }, []);

  useEffect(() => {
    const timer = window.setTimeout(() => {
      const search = query.trim();
      setFilters(current => current.q === search ? current : { ...current, q: search, page: 1 });
    }, 300);
    return () => window.clearTimeout(timer);
  }, [query]);

  useEffect(() => {
    let active = true;
    setResult(null);
    setError("");

    fetchClients(filters).then(data => {
      if (!active) return;
      const lastPage = Math.max(1, Math.ceil(data.total / data.page_size));
      if (filters.page > lastPage) {
        setFilters(current => ({ ...current, page: lastPage }));
      } else {
        setResult(data);
      }
    }).catch(cause => {
      if (active) setError(cause instanceof ApiError ? cause.message : "No se pudieron cargar los clientes.");
    });

    return () => { active = false; };
  }, [filters, attempt]);

  const activeFilterCount = FILTER_FIELDS.filter(({ name }) => filters[name]).length;
  const filtered = Boolean(filters.q || activeFilterCount || filters.client_type || filters.scope === "all");
  const totalPages = result ? Math.ceil(result.total / result.page_size) : 0;

  function reloadClients() {
    setAttempt(current => current + 1);
  }

  function clearFilters() {
    setQuery("");
    setFilters(DEFAULT_FILTERS);
  }

  function changePage(page: number) {
    setFilters(current => ({ ...current, page }));
  }

  return (
    <>
      <header className="flex flex-wrap items-center justify-between gap-3">
        <h1 className="page-title">Clientes</h1>
        <Button type="button" onClick={() => setFormClient(null)} className="min-h-11 gap-2">
          <Plus size={18} aria-hidden="true" /> Nuevo cliente
        </Button>
      </header>

      <Card className="grid min-w-0 gap-2 p-3 sm:gap-3 sm:p-4 xl:grid-cols-[minmax(0,1.5fr)_minmax(0,3fr)]">
        <div className="flex min-w-0 flex-wrap gap-2 xl:col-span-2">
          <div role="group" aria-label="Tipo de cliente" className="grid w-full min-w-0 grid-cols-2 gap-1 rounded-xl bg-muted p-1 sm:w-auto sm:grid-cols-4">
            {TYPE_FILTERS.map(([value, label]) => (
              <button key={value} type="button" aria-pressed={filters.client_type === value} className={`${segmentClass} sm:px-3`}
                onClick={() => setFilters(current => ({ ...current, client_type: value, page: 1 }))}>{label}</button>
            ))}
          </div>
          {currentUser.isAdmin && (
            <div role="group" aria-label="Alcance de clientes" className="grid w-full grid-cols-2 gap-1 rounded-xl bg-muted p-1 sm:w-auto">
              {SCOPE_FILTERS.map(([value, label]) => (
                <button key={value} type="button" aria-pressed={filters.scope === value} className={`${segmentClass} sm:px-3`}
                  onClick={() => setFilters(current => ({ ...current, scope: value, page: 1 }))}>{label}</button>
              ))}
            </div>
          )}
        </div>
        <label className="grid min-w-0 gap-2 text-sm text-secondary">
          <span className="sr-only sm:not-sr-only">Buscar</span>
          <span className="relative min-w-0">
            <Search className="pointer-events-none absolute left-3 top-4 text-subtle" size={16} aria-hidden="true" />
            <Input type="search" value={query} onChange={event => setQuery(event.target.value)}
              placeholder="Nombre, email o teléfono" className="min-w-0 pl-10 text-base" />
          </span>
        </label>
        <Button type="button" variant="ghost" aria-expanded={filtersExpanded} aria-controls="client-filters"
          className="min-h-11 justify-between px-2 sm:hidden" onClick={() => setFiltersExpanded(current => !current)}>
          Filtros ({activeFilterCount} {activeFilterCount === 1 ? "activo" : "activos"})
          <ChevronDown size={18} aria-hidden="true" className={filtersExpanded ? "rotate-180" : undefined} />
        </Button>
        <div id="client-filters" className={`${filtersExpanded ? "grid" : "hidden"} min-w-0 gap-3 sm:grid sm:grid-cols-2`}>
          {FILTER_FIELDS.map(({ name, label, options }) => (
            <label key={name} className="grid min-w-0 gap-2 text-sm text-secondary">
              {label}
              <Select value={filters[name]} className="min-w-0 text-base" onChange={event => {
                const value = event.target.value;
                setFilters(current => ({ ...current, [name]: value, page: 1 }));
              }}>
                <option value="">Todos</option>
                {Object.entries(options).map(([value, text]) => <option key={value} value={value}>{text}</option>)}
              </Select>
            </label>
          ))}
        </div>
      </Card>

      {error ? (
        <Card className="space-y-3 p-5">
          <p role="alert" className="break-words text-danger">{error}</p>
          <Button type="button" variant="secondary" className="min-h-11" onClick={reloadClients}>Reintentar</Button>
        </Card>
      ) : !result ? (
        <Card className="p-5"><p role="status" className="text-subtle">Cargando clientes…</p></Card>
      ) : result.items.length === 0 ? (
        <Card className="space-y-3 p-5">
          <p role="status">{filtered ? "No encontramos clientes con esos filtros." : "Todavía no hay clientes cargados."}</p>
          {filtered && <Button type="button" variant="secondary" className="min-h-11" onClick={clearFilters}>Limpiar filtros</Button>}
        </Card>
      ) : (
        <section aria-label="Resultados de clientes" className="space-y-4">
          <p role="status" className="text-sm text-subtle">{result.total} {result.total === 1 ? "cliente" : "clientes"}</p>
          <div className="grid gap-2 sm:grid-cols-2 sm:gap-4 2xl:grid-cols-3">
            {result.items.map(client => (
              <ClientCard key={client.id} client={client} isOwn={client.owner?.id === Number(currentUser.id)}
                onEdit={() => setFormClient(client)}
                onDelete={canManageClient(client, currentUser) ? () => setDeletingClient(client) : undefined} />
            ))}
          </div>

          {totalPages > 1 && (
            <nav aria-label="Paginación de clientes" className="flex flex-wrap items-center justify-center gap-2 rounded-3xl border border-line bg-surface p-3">
              <Button type="button" variant="secondary" className="min-h-11 gap-1 px-3 disabled:opacity-40"
                disabled={result.page <= 1} onClick={() => changePage(result.page - 1)}>
                <ChevronLeft size={16} aria-hidden="true" /> Anterior
              </Button>
              <span className="px-1 text-center text-sm text-subtle" aria-label={`Página ${result.page} de ${totalPages}`}>
                {result.page} de {totalPages}
              </span>
              <Button type="button" variant="secondary" className="min-h-11 gap-1 px-3 disabled:opacity-40"
                disabled={result.page >= totalPages} onClick={() => changePage(result.page + 1)}>
                Siguiente <ChevronRight size={16} aria-hidden="true" />
              </Button>
            </nav>
          )}
        </section>
      )}

      {formClient !== undefined && (
        <ClientFormDialog client={formClient} onClose={() => setFormClient(undefined)} onSubmit={async data => {
          if (formClient) {
            await updateClient(formClient.id, data);
          } else {
            await createClient(data);
          }
          reloadClients();
        }} />
      )}

      {deletingClient && canManageClient(deletingClient, currentUser) && (
        <DeleteConfirmation title="Eliminar cliente"
          description={`¿Querés eliminar a ${clientFullName(deletingClient)}? También se borran sus intereses, visitas y propuestas (el historial queda). Esta acción no se puede deshacer.`}
          onClose={() => setDeletingClient(null)}
          onConfirm={async () => {
            await deleteClient(deletingClient.id);
            reloadClients();
          }} />
      )}
    </>
  );
}
