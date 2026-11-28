"use client";

import { useCallback } from "react";
import { fetchProperties } from "@/lib/properties-api";
import type { PropertyRef } from "@/types/crm";
import { EMPTY_PROPERTY_FILTERS } from "@/types/property";
import { formatMoney } from "./format";
import { PropertyThumb } from "./record-details";
import { SearchPicker } from "./search-picker";

async function searchProperties(q: string): Promise<PropertyRef[]> {
  const { items } = await fetchProperties({ ...EMPTY_PROPERTY_FILTERS, q });
  return items.map(({ id, address, price, currency, status, operation_type, cover }) => ({
    id, address, price, currency, status, operation_type, cover_thumb: cover?.urls.thumb ?? null
  }));
}

export function PropertyPicker({ value, onChange, error, label = "Propiedad", excluded }: {
  value: PropertyRef | null;
  onChange: (property: PropertyRef | null) => void;
  error?: string;
  label?: string;
  excluded?: readonly { id: number }[];
}) {
  const search = useCallback(async (query: string) => {
    const properties = await searchProperties(query);
    return excluded ? properties.filter(property => !excluded.some(item => item.id === property.id)) : properties;
  }, [excluded]);

  return <SearchPicker label={label} placeholder="Dirección o localidad" value={value}
    onChange={onChange} search={search} error={error}
    render={property => <>
      <PropertyThumb src={property.cover_thumb} />
      <span className="min-w-0 [overflow-wrap:anywhere]">
        <span className="block">{property.address}</span>
        <span className="block text-sm text-stone-400">
          {property.price == null ? "Sin precio" : formatMoney(property.price, property.currency)}
        </span>
      </span>
    </>} />;
}
