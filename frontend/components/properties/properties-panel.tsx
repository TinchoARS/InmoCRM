"use client";

import { useEffect, useRef, useState } from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { ArrowUpRight, Home, Images, Plus } from "lucide-react";
import { useCurrentUser } from "@/components/current-user";
import { Button } from "@/components/ui/button";
import { Card } from "@/components/ui/card";
import { ApiError } from "@/lib/http";
import { fetchProperties } from "@/lib/properties-api";
import {
  EMPTY_PROPERTY_FILTERS, PROPERTY_OPERATION_LABELS, PROPERTY_TYPE_LABELS,
  type PropertyFilters, type PropertyListResponse
} from "@/types/property";
import { PropertyFiltersCard } from "./property-filters-card";
import { PropertyFormDialog } from "./property-form-dialog";
import { PropertyStatusBadge } from "./property-status-badge";
import { PropertyThumbnail } from "./property-thumbnail";

export function PropertiesPanel({ initialOnlyMine }: { initialOnlyMine: boolean }) {
  const router = useRouter();
  const { id } = useCurrentUser();
  const [filters, setFilters] = useState<PropertyFilters>(() => ({
    ...EMPTY_PROPERTY_FILTERS,
    created_by: initialOnlyMine ? id : ""
  }));
  const lastRequested = useRef(EMPTY_PROPERTY_FILTERS);
  const [result, setResult] = useState<PropertyListResponse | null>(null);
  const [error, setError] = useState("");
  const [attempt, setAttempt] = useState(0);
  const [creating, setCreating] = useState(false);

  useEffect(() => {
    let active = true;
    setResult(null);
    setError("");
    const q = filters.q.trim();
    const textChanged = q !== lastRequested.current.q
      || filters.area_min !== lastRequested.current.area_min || filters.area_max !== lastRequested.current.area_max;
    const timer = window.setTimeout(() => {
      lastRequested.current = { ...filters, q };
      fetchProperties(lastRequested.current).then(data => {
        if (!active) return;
        const lastPage = Math.max(1, Math.ceil(data.total / data.page_size));
        if (filters.page > lastPage) {
          setFilters(current => ({ ...current, page: lastPage }));
        } else {
          setResult(data);
        }
      }).catch(error => {
        if (active) setError(error instanceof ApiError ? error.message : "No se pudieron cargar las propiedades.");
      });
    }, textChanged ? 300 : 0);
    return () => {
      active = false;
      window.clearTimeout(timer);
    };
  }, [filters, attempt]);

  const filtered = Object.keys(EMPTY_PROPERTY_FILTERS).some(key => {
    const name = key as keyof PropertyFilters;
    return name !== "page" && (name === "q" ? filters.q.trim() : filters[name]) !== EMPTY_PROPERTY_FILTERS[name];
  });
  const pages = result ? Math.ceil(result.total / result.page_size) : 0;

  return (
    <>
      <header className="flex flex-wrap items-center justify-between gap-3">
        <h1 className="page-title">Propiedades</h1>
        <Button className="min-h-11 w-full gap-2 sm:w-auto" onClick={() => setCreating(true)}><Plus size={18} />Nueva propiedad</Button>
      </header>
      <div className="grid min-w-0 items-start gap-4 xl:grid-cols-[240px_minmax(0,1fr)] xl:gap-6 2xl:grid-cols-[260px_minmax(0,1fr)]">
        <PropertyFiltersCard filters={filters} userId={id} filtered={filtered} onChange={setFilters} />

        <section aria-label="Resultados de propiedades" className="min-w-0 space-y-3 sm:space-y-4">
          {error ? (
            <Card className="space-y-3 p-5"><p role="alert" className="text-danger">{error}</p>
              <Button variant="secondary" onClick={() => setAttempt(value => value + 1)}>Reintentar</Button></Card>
          ) : !result ? (
            <p role="status" className="py-6 text-subtle">Cargando propiedades…</p>
          ) : (
            <>
              <p role="status" className="text-sm font-medium text-subtle">{result.total} {result.total === 1 ? "propiedad" : "propiedades"}</p>
              {result.items.length === 0 && (
                <Card className="p-6">
                  <p>{filtered ? "No encontramos propiedades con esos filtros." : "Todavía no hay propiedades cargadas."}</p>
                </Card>
              )}
              <div className="grid gap-3 sm:grid-cols-2 sm:gap-4 2xl:grid-cols-3">
                {result.items.map(property => (
                  <Link key={property.id} href={`/dashboard/propiedades/${property.id}`}
                    className="group relative flex min-w-0 items-center gap-3 rounded-2xl border border-line bg-surface p-2.5 shadow-soft transition hover:border-brand/40 hover:shadow-lifted sm:flex-col sm:items-stretch sm:gap-0 sm:p-0">
                    <div className="relative flex size-[6.25rem] shrink-0 items-center justify-center overflow-hidden rounded-xl bg-gradient-to-br from-forest-soft to-brand-soft sm:aspect-[16/9] sm:h-auto sm:w-full sm:rounded-b-none sm:rounded-t-[15px]">
                      <PropertyThumbnail key={property.cover?.urls.thumb} src={property.cover?.urls.thumb} alt=""
                        fallback={
                          <span className="grid size-11 place-items-center rounded-full bg-surface/70 text-forest sm:size-14">
                            <Home size={23} strokeWidth={1.6} aria-hidden="true" />
                          </span>
                        } />
                      {property.image_count > 0 && <span className="absolute bottom-3 right-3 hidden items-center gap-1.5 rounded-full bg-forest-deep/90 px-2.5 py-1 text-xs font-semibold text-white sm:inline-flex">
                        <Images size={14} aria-hidden="true" />{property.image_count} {property.image_count === 1 ? "foto" : "fotos"}
                      </span>}
                    </div>
                    <div className="flex min-w-0 flex-1 flex-col items-start gap-1 [overflow-wrap:anywhere] sm:gap-2 sm:p-4">
                      <p className="text-xs font-semibold text-brand-strong">
                        {PROPERTY_TYPE_LABELS[property.property_type]} · {PROPERTY_OPERATION_LABELS[property.operation_type]}
                      </p>
                      <h2 className="line-clamp-2 font-semibold leading-tight sm:line-clamp-none sm:text-lg">{property.address}</h2>
                      <p className="text-xs text-secondary sm:text-sm">{property.city}</p>
                      <PropertyStatusBadge status={property.status} className="sm:absolute sm:left-3 sm:top-3" />
                      <p className="w-full truncate text-xs text-subtle sm:whitespace-normal">{property.created_by ? `Cargada por ${property.created_by.name}` : "Cargada por: sin dato"}</p>
                      <div className="mt-auto flex w-full items-center justify-between gap-1 text-brand-strong sm:border-t sm:border-line sm:pt-3">
                        <p className="text-sm font-bold tabular-nums sm:text-base">{property.price === null ? "Sin precio" : `${property.currency} ${property.price.toLocaleString("es-AR")}`}</p>
                        <ArrowUpRight size={17} aria-hidden="true" className="shrink-0" />
                      </div>
                    </div>
                  </Link>
                ))}
              </div>
              {pages > 1 && <nav aria-label="Paginación" className="flex flex-wrap items-center justify-center gap-2">
                <Button variant="secondary" className="min-h-11 disabled:opacity-40" disabled={filters.page <= 1} onClick={() => setFilters(f => ({ ...f, page: f.page - 1 }))}>Anterior</Button>
                <span className="text-sm text-subtle">{filters.page} de {pages}</span>
                <Button variant="secondary" className="min-h-11 disabled:opacity-40" disabled={filters.page >= pages} onClick={() => setFilters(f => ({ ...f, page: f.page + 1 }))}>Siguiente</Button>
              </nav>}
            </>
          )}
        </section>
      </div>
      {creating && <PropertyFormDialog onClose={() => setCreating(false)} onSaved={saved => {
        setCreating(false);
        router.push(`/dashboard/propiedades/${saved.id}`);
      }} />}
    </>
  );
}
