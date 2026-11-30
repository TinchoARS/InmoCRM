"use client";

import { useState } from "react";
import { ChevronDown, Search, SlidersHorizontal } from "lucide-react";
import { Button } from "@/components/ui/button";
import { Card } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { Select } from "@/components/ui/select";
import {
  EMPTY_PROPERTY_FILTERS, PROPERTY_OPERATION_LABELS, PROPERTY_STATUS_LABELS, PROPERTY_TYPE_LABELS,
  STATUS_BY_OPERATION, type PropertyFilters, type PropertyOperationType, type PropertyStatus,
  type PropertyType
} from "@/types/property";

const operations: Array<[PropertyFilters["operation_type"], string]> = [
  ["", "Todas"],
  ...(Object.entries(PROPERTY_OPERATION_LABELS) as Array<[PropertyOperationType, string]>)
];
const extraKeys = ["property_type", "bedrooms_min", "bathrooms_min", "area_min", "area_max"] as const;

export function PropertyFiltersCard({ filters, userId, filtered, onChange }: {
  filters: PropertyFilters;
  userId: string;
  filtered: boolean;
  onChange: (filters: PropertyFilters) => void;
}) {
  const [expanded, setExpanded] = useState(false);
  const operation = filters.operation_type;
  const onlyMine = filters.created_by === userId;
  const extraCount = extraKeys.filter(key => filters[key] !== "").length;

  function change(changes: Partial<Omit<PropertyFilters, "page">>) {
    const next = { ...filters, ...changes, page: 1 };
    if (!next.operation_type && !next.q.trim()) {
      for (const key of extraKeys) next[key] = "";
      setExpanded(false);
    }
    onChange(next);
  }

  function changeOperation(value: PropertyFilters["operation_type"]) {
    if (value === operation) return;
    const status = filters.status;
    change({
      operation_type: value,
      status: value && status && STATUS_BY_OPERATION[value].includes(status) ? status : ""
    });
  }

  return (
    <Card className="space-y-4 p-4">
      <h2 className="flex items-center gap-2 text-sm font-semibold">
        <SlidersHorizontal size={17} aria-hidden="true" className="text-brand" /> Filtros
      </h2>
      <fieldset className="grid min-w-0 gap-2">
        <legend className="mb-2 text-sm text-secondary">Operación</legend>
        <div className="grid grid-cols-4 gap-0.5 rounded-2xl border border-line bg-muted p-1 sm:justify-self-start xl:grid-cols-2 xl:justify-self-stretch">
          {operations.map(([value, label]) => (
            <Button key={value} type="button" variant={operation === value ? "default" : "ghost"}
              aria-pressed={operation === value} className="min-h-11 min-w-11 rounded-xl px-1 py-2 text-xs sm:px-4 sm:text-sm xl:px-1.5"
              onClick={() => changeOperation(value)}>{label}</Button>
          ))}
        </div>
      </fieldset>
      <div className="grid gap-3 sm:grid-cols-2 xl:grid-cols-1">
        {operation && <label className="grid min-w-0 gap-2 text-sm text-secondary">
          Estado
          <Select value={filters.status} className="text-base" onChange={event => change({ status: event.target.value as PropertyStatus | "" })}>
            <option value="">Todos</option>
            {STATUS_BY_OPERATION[operation].map(value => <option key={value} value={value}>{PROPERTY_STATUS_LABELS[value]}</option>)}
          </Select>
        </label>}
        <label className="grid min-w-0 gap-2 text-sm text-secondary">
          Buscar
          <span className="relative">
            <Search aria-hidden className="pointer-events-none absolute left-3 top-4 text-subtle" size={16} />
            <Input type="search" value={filters.q} onChange={event => change({ q: event.target.value })}
              placeholder="Dirección o ciudad" className="pl-10 text-base" />
          </span>
        </label>
      </div>
      {(operation || filters.q.trim()) && <div className="border-y border-line md:py-3">
        <Button type="button" variant="ghost" aria-expanded={expanded} aria-controls="property-extra-filters"
          className="min-h-11 w-full justify-between px-0 md:hidden" onClick={() => setExpanded(value => !value)}>
          Más filtros ({extraCount} {extraCount === 1 ? "activo" : "activos"})
          <ChevronDown size={17} aria-hidden className={expanded ? "rotate-180" : undefined} />
        </Button>
        <div id="property-extra-filters"
          className={`grid-cols-2 gap-3 pb-3 md:grid md:grid-cols-3 md:pb-0 xl:grid-cols-2 ${expanded ? "grid" : "hidden"}`}>
          <label className="col-span-2 grid min-w-0 gap-2 text-sm text-secondary md:col-span-1 xl:col-span-2">
            Tipo de propiedad
            <Select value={filters.property_type} className="min-w-0 text-base" onChange={event => change({ property_type: event.target.value as PropertyType | "" })}>
              <option value="">Todos</option>
              {Object.entries(PROPERTY_TYPE_LABELS).map(([value, label]) => <option key={value} value={value}>{label}</option>)}
            </Select>
          </label>
          {([
            ["bedrooms_min", "Dormitorios", [1, 2, 3, 4]],
            ["bathrooms_min", "Baños", [1, 2, 3]]
          ] as const).map(([key, label, counts]) => (
            <label key={key} className="grid min-w-0 gap-2 text-sm text-secondary">
              {label}
              <Select value={filters[key]} className="min-w-0 text-base" onChange={event => change({ [key]: event.target.value })}>
                <option value="">Cualquiera</option>
                {counts.map(count => <option key={count} value={count}>{count}+</option>)}
              </Select>
            </label>
          ))}
          {([["area_min", "m² mínimo"], ["area_max", "m² máximo"]] as const).map(([key, label]) => (
            <label key={key} className="grid min-w-0 gap-2 text-sm text-secondary">
              {label}
              <Input inputMode="decimal" value={filters[key]} className="min-w-0 text-base" onChange={event => {
                const value = event.target.value;
                if (/^\d*(?:[.,]\d*)?$/.test(value)) change({ [key]: value });
              }} />
            </label>
          ))}
        </div>
      </div>}
      <div className="flex flex-wrap items-center justify-between gap-x-2 gap-y-1">
        <Button type="button" variant="ghost" role="switch" aria-checked={onlyMine}
          className="min-h-11 gap-2 px-0" onClick={() => change({ created_by: onlyMine ? "" : userId })}>
          <span aria-hidden className={`inline-flex h-6 w-11 items-center rounded-full border border-edge p-0.5 ${onlyMine ? "justify-end bg-brand" : "bg-muted"}`}>
            <span className={`size-4 rounded-full ${onlyMine ? "bg-white" : "bg-edge"}`} />
          </span>
          Solo las mías
        </Button>
        {filtered && <Button type="button" variant="ghost" className="min-h-11 px-1 underline" onClick={() => {
          setExpanded(false);
          onChange(EMPTY_PROPERTY_FILTERS);
        }}>Limpiar filtros</Button>}
      </div>
    </Card>
  );
}
