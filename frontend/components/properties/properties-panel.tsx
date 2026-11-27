"use client";

import { useEffect, useRef, useState } from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { Home, Images, Plus } from "lucide-react";
import { useCurrentUser } from "@/components/current-user";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card } from "@/components/ui/card";
import { ApiError } from "@/lib/http";
import { fetchProperties } from "@/lib/properties-api";
import {
  EMPTY_PROPERTY_FILTERS, PROPERTY_OPERATION_LABELS, PROPERTY_STATUS_LABELS, PROPERTY_TYPE_LABELS,
  type PropertyFilters, type PropertyListResponse
} from "@/types/property";
import { PropertyFiltersCard } from "./property-filters-card";
import { PropertyFormDialog } from "./property-form-dialog";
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
        <h1 className="text-3xl font-semibold tracking-tight sm:text-4xl">Propiedades</h1>
        <Button className="min-h-11 w-full gap-2 sm:w-auto" onClick={() => setCreating(true)}><Plus size={18} />Nueva propiedad</Button>
      </header>
      <PropertyFiltersCard filters={filters} userId={id} filtered={filtered} onChange={setFilters} />

      {error ? (
        <Card className="space-y-3 p-5"><p role="alert" className="text-red-300">{error}</p>
          <Button variant="secondary" onClick={() => setAttempt(value => value + 1)}>Reintentar</Button></Card>
      ) : !result ? (
        <p role="status" className="py-6 text-stone-400">Cargando propiedades…</p>
      ) : (
        <>
          <p role="status" className="text-sm text-stone-400">{result.total} {result.total === 1 ? "propiedad" : "propiedades"}</p>
          {result.items.length === 0 && (
            <Card className="space-y-3 p-6">
              <p>{filtered ? "No encontramos propiedades con esos filtros." : "Todavía no hay propiedades cargadas."}</p>
            </Card>
          )}
          <div className="grid gap-2 sm:grid-cols-2 sm:gap-4 xl:grid-cols-3">
            {result.items.map(property => (
              <Link key={property.id} href={`/dashboard/propiedades/${property.id}`}
                className="group relative flex min-w-0 items-center gap-3 overflow-hidden rounded-2xl border border-white/10 bg-white/5 p-2 transition hover:border-white/30 focus-visible:outline-white sm:block sm:rounded-3xl sm:p-0">
                <div className="relative flex size-24 shrink-0 items-center justify-center overflow-hidden rounded-xl bg-black/25 sm:aspect-[16/9] sm:h-auto sm:w-full sm:rounded-none">
                  {property.cover ? <PropertyThumbnail key={property.cover.urls.thumb} src={property.cover.urls.thumb} alt="" /> :
                    <Home size={24} aria-hidden className="text-stone-400 sm:size-8 sm:text-stone-600" />}
                  <span className="absolute bottom-3 right-3 hidden items-center gap-1.5 rounded-full bg-black/80 px-2.5 py-1 text-sm text-stone-300 sm:inline-flex">
                    <Images size={14} />{property.image_count} {property.image_count === 1 ? "foto" : "fotos"}
                  </span>
                </div>
                <div className="flex min-w-0 flex-1 flex-col items-start [overflow-wrap:anywhere] sm:gap-2 sm:p-4">
                  <h2 className="line-clamp-2 font-semibold leading-tight sm:line-clamp-none sm:text-xl">{property.address}</h2>
                  <p className="font-bold sm:order-last sm:pt-1 sm:font-medium">{property.price === null ? "Sin precio" : `${property.currency} ${property.price.toLocaleString("es-AR")}`}</p>
                  <p className="w-full truncate text-sm text-stone-300 sm:whitespace-normal">
                    {PROPERTY_TYPE_LABELS[property.property_type]} · {PROPERTY_OPERATION_LABELS[property.operation_type]}
                    <span className="hidden sm:inline"> · {property.city}</span>
                  </p>
                  <Badge className="my-0.5 bg-black/80 text-white sm:absolute sm:left-3 sm:top-3 sm:my-0">{PROPERTY_STATUS_LABELS[property.status]}</Badge>
                  <p className="w-full truncate text-sm text-stone-300 sm:whitespace-normal">{property.created_by ? `Cargada por ${property.created_by.name}` : "Cargada por: sin dato"}</p>
                </div>
              </Link>
            ))}
          </div>
          {pages > 1 && <nav aria-label="Paginación" className="flex flex-wrap items-center justify-center gap-2">
            <Button variant="secondary" className="min-h-11 disabled:opacity-40" disabled={filters.page <= 1} onClick={() => setFilters(f => ({ ...f, page: f.page - 1 }))}>Anterior</Button>
            <span className="text-sm text-stone-400">{filters.page} de {pages}</span>
            <Button variant="secondary" className="min-h-11 disabled:opacity-40" disabled={filters.page >= pages} onClick={() => setFilters(f => ({ ...f, page: f.page + 1 }))}>Siguiente</Button>
          </nav>}
        </>
      )}
      {creating && <PropertyFormDialog onClose={() => setCreating(false)} onSaved={saved => {
        setCreating(false);
        router.push(`/dashboard/propiedades/${saved.id}`);
      }} />}
    </>
  );
}
