"use client";

import { useCallback, useEffect, useState } from "react";
import { Home, Pencil, Plus, Search, Trash2 } from "lucide-react";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Select } from "@/components/ui/select";
import { PropertyFormDialog } from "@/components/properties/property-form-dialog";
import {
  createProperty,
  deleteProperty,
  fetchProperties,
  propertyImageUrl,
  updateProperty
} from "@/lib/properties-api";
import type { Property, PropertyFilters, PropertyFormData } from "@/types/property";
import {
  PROPERTY_OPERATION_LABELS,
  PROPERTY_STATUS_LABELS,
  PROPERTY_TYPE_LABELS
} from "@/types/property";

const DEFAULT_FILTERS: PropertyFilters = {
  q: "",
  status: "",
  operation_type: "",
  property_type: "",
  page: 1
};

function formatPrice(property: Property) {
  if (property.price === null) {
    return "Sin precio";
  }

  return `${property.currency} ${new Intl.NumberFormat("es-AR").format(property.price)}`;
}

export function PropertiesPanel() {
  const [filters, setFilters] = useState<PropertyFilters>(DEFAULT_FILTERS);
  const [debouncedQuery, setDebouncedQuery] = useState("");
  const [properties, setProperties] = useState<Property[]>([]);
  const [total, setTotal] = useState(0);
  const [loading, setLoading] = useState(true);
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [dialogOpen, setDialogOpen] = useState(false);
  const [editingProperty, setEditingProperty] = useState<Property | null>(null);

  useEffect(() => {
    const timeout = window.setTimeout(() => {
      setDebouncedQuery(filters.q);
      setFilters((current) => ({ ...current, page: 1 }));
    }, 300);

    return () => window.clearTimeout(timeout);
  }, [filters.q]);

  const loadProperties = useCallback(async () => {
    setLoading(true);
    setError(null);

    try {
      const response = await fetchProperties({
        q: debouncedQuery || undefined,
        status: filters.status || undefined,
        operation_type: filters.operation_type || undefined,
        property_type: filters.property_type || undefined,
        page: filters.page
      });
      setProperties(response.items);
      setTotal(response.total);
    } catch {
      setError("No se pudieron cargar las propiedades.");
      setProperties([]);
      setTotal(0);
    } finally {
      setLoading(false);
    }
  }, [debouncedQuery, filters.operation_type, filters.page, filters.property_type, filters.status]);

  useEffect(() => {
    void loadProperties();
  }, [loadProperties]);

  const totalPages = Math.max(1, Math.ceil(total / 20));

  function openCreateDialog() {
    setEditingProperty(null);
    setDialogOpen(true);
  }

  function openEditDialog(property: Property) {
    setEditingProperty(property);
    setDialogOpen(true);
  }

  async function handleSave(data: PropertyFormData) {
    setSaving(true);

    try {
      if (editingProperty) {
        await updateProperty(editingProperty.id, data);
      } else {
        await createProperty(data);
      }

      await loadProperties();
    } finally {
      setSaving(false);
    }
  }

  async function handleDelete(property: Property) {
    const confirmed = window.confirm(`¿Eliminar ${property.title}?`);

    if (!confirmed) {
      return;
    }

    try {
      await deleteProperty(property.id);
      await loadProperties();
    } catch {
      setError("No se pudo eliminar la propiedad.");
    }
  }

  return (
    <>
      <section className="flex flex-wrap items-start justify-between gap-4">
        <div>
          <p className="text-xs uppercase tracking-[0.28em] text-stone-400">Semana 3</p>
          <h1 className="mt-2 text-4xl font-semibold">Propiedades</h1>
          <p className="mt-2 max-w-2xl text-sm leading-6 text-stone-400">
            Alta, edición, búsqueda, filtros e imagen principal para el inventario inmobiliario.
          </p>
        </div>

        <Button onClick={openCreateDialog} className="gap-2">
          <Plus size={16} /> Nueva propiedad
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
                placeholder="Título, dirección o ciudad"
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
                  status: event.target.value as PropertyFilters["status"],
                  page: 1
                }))
              }
            >
              <option value="">Todos</option>
              {Object.entries(PROPERTY_STATUS_LABELS).map(([value, label]) => (
                <option key={value} value={value}>
                  {label}
                </option>
              ))}
            </Select>
          </label>

          <label className="grid gap-2 text-sm text-stone-300">
            Operación
            <Select
              value={filters.operation_type}
              onChange={(event) =>
                setFilters((current) => ({
                  ...current,
                  operation_type: event.target.value as PropertyFilters["operation_type"],
                  page: 1
                }))
              }
            >
              <option value="">Todas</option>
              {Object.entries(PROPERTY_OPERATION_LABELS).map(([value, label]) => (
                <option key={value} value={value}>
                  {label}
                </option>
              ))}
            </Select>
          </label>

          <label className="grid gap-2 text-sm text-stone-300">
            Tipo
            <Select
              value={filters.property_type}
              onChange={(event) =>
                setFilters((current) => ({
                  ...current,
                  property_type: event.target.value as PropertyFilters["property_type"],
                  page: 1
                }))
              }
            >
              <option value="">Todos</option>
              {Object.entries(PROPERTY_TYPE_LABELS).map(([value, label]) => (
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

        <div className="grid divide-y divide-white/10">
          {loading ? (
            <p className="px-5 py-10 text-center text-sm text-stone-400">Cargando propiedades...</p>
          ) : properties.length === 0 ? (
            <p className="px-5 py-10 text-center text-sm text-stone-400">
              No hay propiedades para mostrar con los filtros actuales.
            </p>
          ) : (
            properties.map((property) => {
              const imageUrl = propertyImageUrl(property.cover_image_url);

              return (
                <article key={property.id} className="grid gap-4 p-5 lg:grid-cols-[116px_1fr_auto]">
                  <div className="flex h-24 w-full items-center justify-center overflow-hidden rounded-2xl border border-white/10 bg-black/25 lg:w-28">
                    {imageUrl ? (
                      <img src={imageUrl} alt={property.title} className="h-full w-full object-cover" />
                    ) : (
                      <Home size={24} className="text-stone-500" />
                    )}
                  </div>

                  <div>
                    <div className="flex flex-wrap items-center gap-2">
                      <h2 className="text-lg font-semibold">{property.title}</h2>
                      <Badge>{PROPERTY_STATUS_LABELS[property.status]}</Badge>
                    </div>
                    <p className="mt-1 text-sm text-stone-400">
                      {property.address}, {property.city}
                    </p>
                    <p className="mt-3 text-sm text-stone-300">
                      {PROPERTY_OPERATION_LABELS[property.operation_type]} · {PROPERTY_TYPE_LABELS[property.property_type]} ·{" "}
                      {formatPrice(property)}
                    </p>
                    <p className="mt-1 text-xs text-stone-500">
                      {property.bedrooms ?? 0} dorm. · {property.bathrooms ?? 0} baños ·{" "}
                      {property.area_m2 ? `${property.area_m2} m2` : "Sin superficie"}
                    </p>
                  </div>

                  <div className="flex items-start gap-2">
                    <Button variant="ghost" className="px-3 py-2" onClick={() => openEditDialog(property)}>
                      <Pencil size={16} />
                    </Button>
                    <Button variant="ghost" className="px-3 py-2" onClick={() => void handleDelete(property)}>
                      <Trash2 size={16} />
                    </Button>
                  </div>
                </article>
              );
            })
          )}
        </div>

        <div className="flex flex-wrap items-center justify-between gap-3 border-t border-white/10 px-5 py-4 text-sm text-stone-400">
          <p>
            {total} propiedad{total === 1 ? "" : "es"} encontradas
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

      <PropertyFormDialog
        open={dialogOpen}
        title={editingProperty ? "Editar propiedad" : "Nueva propiedad"}
        initialData={editingProperty}
        loading={saving}
        onClose={() => setDialogOpen(false)}
        onSubmit={handleSave}
      />
    </>
  );
}
