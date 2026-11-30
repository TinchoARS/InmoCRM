"use client";

import { useRef, useState, type FormEvent } from "react";
import { X } from "lucide-react";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Select } from "@/components/ui/select";
import { PropertyDialog } from "./property-dialog";
import { ApiError } from "@/lib/http";
import { createProperty, updateProperty } from "@/lib/properties-api";
import {
  EMPTY_PROPERTY_FORM, PROPERTY_CURRENCY_LABELS, PROPERTY_OPERATION_LABELS,
  PROPERTY_STATUS_LABELS, PROPERTY_TYPE_LABELS, STATUS_BY_OPERATION,
  type PropertyDetail, type PropertyFormData, type PropertyOperationType
} from "@/types/property";

function propertyToForm(property: PropertyDetail): PropertyFormData {
  return {
    address: property.address,
    city: property.city,
    operation_type: property.operation_type,
    property_type: property.property_type,
    status: STATUS_BY_OPERATION[property.operation_type].includes(property.status) ? property.status : "disponible",
    price: property.price?.toString() ?? "",
    currency: property.currency,
    bedrooms: property.bedrooms?.toString() ?? "",
    bathrooms: property.bathrooms?.toString() ?? "",
    area_m2: property.area_m2?.toString() ?? "",
    description: property.description ?? ""
  };
}

type Field = {
  name: keyof PropertyFormData;
  label: string;
  options?: Record<string, string>;
  step?: number | "any";
  required?: boolean;
  wide?: boolean;
};

const fields: Field[] = [
  { name: "operation_type", label: "Operación", options: PROPERTY_OPERATION_LABELS },
  { name: "status", label: "Estado", options: PROPERTY_STATUS_LABELS },
  { name: "address", label: "Dirección", required: true },
  { name: "city", label: "Ciudad", required: true },
  { name: "property_type", label: "Tipo de propiedad", options: PROPERTY_TYPE_LABELS },
  { name: "currency", label: "Moneda", options: PROPERTY_CURRENCY_LABELS },
  { name: "price", label: "Precio", step: "any" },
  { name: "area_m2", label: "Superficie (m²)", step: "any" },
  { name: "bedrooms", label: "Dormitorios", step: 1 },
  { name: "bathrooms", label: "Baños", step: 1 },
  { name: "description", label: "Descripción", wide: true }
];

export function PropertyFormDialog({ property, onClose, onSaved }: {
  property?: PropertyDetail;
  onClose: () => void;
  onSaved: (property: PropertyDetail) => void;
}) {
  const [form, setForm] = useState(() => property ? propertyToForm(property) : EMPTY_PROPERTY_FORM);
  const [saving, setSaving] = useState(false);
  const [message, setMessage] = useState("");
  const [errors, setErrors] = useState<Record<string, string>>({});
  const scrollArea = useRef<HTMLFieldSetElement>(null);

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (saving) return;
    setSaving(true);
    setErrors({});
    setMessage("");
    try {
      const saved = property ? await updateProperty(property.id, form) : await createProperty(form);
      onSaved(saved);
    } catch (error) {
      setMessage(error instanceof ApiError ? error.message : "No se pudo guardar. Revisá la conexión e intentá de nuevo.");
      if (error instanceof ApiError) setErrors(error.fieldErrors);
      scrollArea.current?.scrollTo({ top: 0 });
    } finally {
      setSaving(false);
    }
  }

  return (
    <PropertyDialog titleId="property-form-title" onClose={() => { if (!saving) onClose(); }}
      className="h-dvh max-h-dvh w-full max-w-none sm:h-auto sm:max-h-[90dvh] sm:max-w-2xl sm:rounded-3xl sm:border sm:border-line">
      <form onSubmit={submit} className="flex h-full max-h-[inherit] flex-col">
        <header className="flex items-center justify-between gap-3 border-b border-line px-5 py-3">
          <h2 id="property-form-title" className="text-xl font-semibold">{property ? "Editar propiedad" : "Nueva propiedad"}</h2>
          <Button type="button" variant="ghost" aria-label="Cerrar" className="size-11 p-0" disabled={saving} onClick={onClose}><X size={20} /></Button>
        </header>
        <fieldset ref={scrollArea} disabled={saving} className="min-h-0 min-w-0 flex-1 overflow-y-auto overscroll-contain p-5 sm:flex-auto">
          {message && <p role="alert" className="mb-4 rounded-xl bg-danger-soft p-3 text-sm text-danger">{message}</p>}
          <div className="grid gap-4 sm:grid-cols-2">
            {fields.map(({ name, label, options, step, wide, required }) => {
              const selectOptions = name === "status"
                ? STATUS_BY_OPERATION[form.operation_type].map(status => [status, PROPERTY_STATUS_LABELS[status]])
                : options && Object.entries(options);
              const props = {
                id: `property-${name}`, name, value: form[name], required,
                "aria-invalid": Boolean(errors[name]),
                "aria-describedby": errors[name] ? `error-${name}` : undefined,
                className: "min-w-0 text-base aria-[invalid=true]:border-danger-line",
                onChange: (event: React.ChangeEvent<HTMLInputElement | HTMLSelectElement | HTMLTextAreaElement>) => {
                  const value = event.target.value;
                  if (name === "operation_type") {
                    const operation = value as PropertyOperationType;
                    setForm(current => ({
                      ...current,
                      operation_type: operation,
                      status: STATUS_BY_OPERATION[operation].includes(current.status) ? current.status : "disponible"
                    }));
                    setErrors(current => ({ ...current, operation_type: "", status: "" }));
                  } else {
                    setForm(current => ({ ...current, [name]: value }));
                    if (errors[name]) setErrors(current => ({ ...current, [name]: "" }));
                  }
                }
              };
              return (
                <div key={name} className={`grid min-w-0 content-start gap-1.5 ${wide ? "sm:col-span-2" : ""}`}>
                  <label htmlFor={props.id} className="text-sm text-secondary">{label}</label>
                  {selectOptions ? (
                    <Select {...props}>{selectOptions.map(([value, text]) => <option key={value} value={value}>{text}</option>)}</Select>
                  ) : name === "description" ? (
                    <textarea {...props} rows={3} className={`w-full rounded-xl border border-edge bg-field p-3 focus:border-brand ${props.className}`} />
                  ) : (
                    <Input {...props} type={step ? "number" : "text"} step={step} min={step ? 0 : undefined}
                      inputMode={step ? (step === 1 ? "numeric" : "decimal") : undefined} />
                  )}
                  {errors[name] && <p id={`error-${name}`} className="text-sm text-danger">{errors[name]}</p>}
                </div>
              );
            })}
          </div>
        </fieldset>
        <footer className="flex shrink-0 justify-end gap-2 border-t border-line p-4 pb-[max(1rem,env(safe-area-inset-bottom))]">
          <Button type="button" variant="secondary" disabled={saving} onClick={onClose}>Cancelar</Button>
          <Button type="submit" className="flex-1 sm:flex-none" disabled={saving}>{saving ? "Guardando…" : property ? "Guardar cambios" : "Crear propiedad"}</Button>
        </footer>
      </form>
    </PropertyDialog>
  );
}
