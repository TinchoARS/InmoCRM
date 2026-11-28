"use client";

import { cloneElement, useId, type ReactElement } from "react";
import { Button } from "@/components/ui/button";
import type { ClientRef, PropertyRef } from "@/types/crm";
import { ClientPicker } from "./client-picker";
import { PropertyPicker } from "./property-picker";

export type FixedPair = {
  clientId?: number;
  propertyId?: number;
  clientName?: string;
  propertyAddress?: string;
};

export const textareaClass = "min-h-24 w-full min-w-0 rounded-2xl border border-white/10 bg-black/30 p-3 text-base text-white outline-none focus:border-white/25 aria-[invalid=true]:border-red-400";

export function Field({ label, error, children }: {
  label: string;
  error?: string;
  children: ReactElement<{ id?: string; "aria-invalid"?: boolean; "aria-describedby"?: string }>;
}) {
  const id = useId();
  return <div className="grid min-w-0 content-start gap-1.5">
    <label htmlFor={id} className="text-sm text-stone-300">{label}</label>
    {cloneElement(children, { id, "aria-invalid": Boolean(error), "aria-describedby": error ? `${id}-error` : undefined })}
    {error && <FieldError id={`${id}-error`} error={error} />}
  </div>;
}

export function FieldError({ id, error }: { id?: string; error?: string }) {
  return error ? <p id={id} className="break-words text-sm text-red-300">{error}</p> : null;
}

export function Segments<T extends string>({ label, options, value, onChange, error }: {
  label: string;
  options: Record<T, string>;
  value: T;
  onChange: (value: T) => void;
  error?: string;
}) {
  const id = useId();
  return <div className="grid min-w-0 gap-1.5">
    <p id={id} className="text-sm text-stone-300">{label}</p>
    <div role="group" aria-labelledby={id} aria-describedby={error ? `${id}-error` : undefined}
      className="flex flex-wrap gap-1 rounded-2xl border border-white/10 bg-black/30 p-1">
      {(Object.keys(options) as T[]).map(option => (
        <Button type="button" key={option} variant={value === option ? "default" : "ghost"}
          aria-pressed={value === option} className="min-h-11 flex-1 rounded-xl px-2 py-2"
          onClick={() => onChange(option)}>{options[option]}</Button>
      ))}
    </div>
    <FieldError id={`${id}-error`} error={error} />
  </div>;
}

export function PairFields({ clientId, propertyId, clientName, propertyAddress, client, property, onClientChange, onPropertyChange, errors }: FixedPair & {
  client: ClientRef | null;
  property: PropertyRef | null;
  onClientChange: (client: ClientRef | null) => void;
  onPropertyChange: (property: PropertyRef | null) => void;
  errors: Record<string, string>;
}) {
  return <>
    {clientId ? <FixedField label="Cliente" value={clientName ?? `Cliente #${clientId}`} error={errors.client_id} />
      : <ClientPicker value={client} onChange={onClientChange} error={errors.client_id} />}
    {propertyId ? <FixedField label="Propiedad" value={propertyAddress ?? `Propiedad #${propertyId}`} error={errors.property_id} />
      : <PropertyPicker value={property} onChange={onPropertyChange} error={errors.property_id} />}
  </>;
}

function FixedField({ label, value, error }: { label: string; value: string; error?: string }) {
  return <div className="grid min-w-0 gap-1">
    <p className="text-sm text-stone-300">{label}</p>
    <p className="rounded-2xl border border-white/10 px-4 py-2 [overflow-wrap:anywhere]">{value}</p>
    <FieldError error={error} />
  </div>;
}
