"use client";

import { useRef, useState, type ChangeEvent, type FormEvent } from "react";
import { X } from "lucide-react";
import { PropertyPicker } from "@/components/crm/property-picker";
import { PropertyDialog } from "@/components/properties/property-dialog";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Select } from "@/components/ui/select";
import { ApiError } from "@/lib/http";
import {
  CLIENT_SOURCE_LABELS,
  CLIENT_STATUS_LABELS,
  CLIENT_TYPE_LABELS,
  EMPTY_CLIENT_FORM,
  type Client,
  type ClientFormData
} from "@/types/client";

type Field = {
  name: Exclude<keyof ClientFormData, "owned_properties">;
  label: string;
  options?: Record<string, string>;
  type?: "tel" | "email";
  autoComplete?: string;
  required?: boolean;
  wide?: boolean;
};

const FIELDS: Field[] = [
  { name: "first_name", label: "Nombre", required: true, autoComplete: "given-name" },
  { name: "last_name", label: "Apellido", autoComplete: "family-name" },
  { name: "phone", label: "Teléfono", required: true, type: "tel", autoComplete: "tel" },
  { name: "email", label: "Email", type: "email", autoComplete: "email" },
  { name: "client_type", label: "Tipo", options: CLIENT_TYPE_LABELS },
  { name: "status", label: "Estado", options: CLIENT_STATUS_LABELS },
  { name: "source", label: "Origen", options: CLIENT_SOURCE_LABELS, wide: true },
  { name: "notes", label: "Notas", wide: true }
];

function clientToForm(client: Client): ClientFormData {
  return {
    first_name: client.first_name,
    last_name: client.last_name,
    email: client.email ?? "",
    phone: client.phone,
    client_type: client.client_type,
    status: client.status,
    source: client.source,
    notes: client.notes ?? "",
    owned_properties: client.owned_properties
  };
}

export function ClientFormDialog({ client, onClose, onSubmit }: {
  client: Client | null;
  onClose: () => void;
  onSubmit: (data: ClientFormData) => Promise<void>;
}) {
  const [form, setForm] = useState(() => client ? clientToForm(client) : EMPTY_CLIENT_FORM);
  const [saving, setSaving] = useState(false);
  const [message, setMessage] = useState("");
  const [errors, setErrors] = useState<Record<string, string>>({});
  const scrollArea = useRef<HTMLFieldSetElement>(null);

  async function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (saving) return;
    setMessage("");
    const validationErrors: Record<string, string> = {};
    if (!form.first_name.trim()) validationErrors.first_name = "Ingresá el nombre.";
    if (form.phone.trim().length < 6) validationErrors.phone = "Ingresá un teléfono (mínimo 6 caracteres).";
    const email = event.currentTarget.elements.namedItem("email") as HTMLInputElement;
    if (email.validity.typeMismatch) validationErrors.email = "Ingresá un email válido.";
    setErrors(validationErrors);
    const firstError = Object.keys(validationErrors)[0];
    if (firstError) {
      const input = event.currentTarget.elements.namedItem(firstError) as HTMLInputElement;
      input.focus();
      return;
    }
    setSaving(true);

    try {
      await onSubmit(form);
      onClose();
    } catch (cause) {
      setMessage(cause instanceof ApiError ? cause.message : "No se pudo guardar el cliente. Intentá de nuevo.");
      if (cause instanceof ApiError) setErrors(cause.fieldErrors);
      const propertySection = cause instanceof ApiError && cause.fieldErrors.property_ids
        ? scrollArea.current?.querySelector("#client-properties")
        : null;
      if (propertySection) {
        propertySection.scrollIntoView({ block: "nearest" });
      } else {
        scrollArea.current?.scrollTo({ top: 0 });
      }
    } finally {
      setSaving(false);
    }
  }

  return (
    <PropertyDialog titleId="client-form-title" onClose={() => { if (!saving) onClose(); }}
      className="h-dvh max-h-dvh w-full max-w-none sm:h-auto sm:max-h-[90dvh] sm:max-w-2xl sm:rounded-3xl sm:border sm:border-white/10">
      <form noValidate onSubmit={handleSubmit} className="flex h-full max-h-[inherit] flex-col">
        <header className="flex shrink-0 items-center justify-between gap-3 border-b border-white/10 px-4 py-2 sm:px-5 sm:py-3">
          <h2 id="client-form-title" className="text-xl font-semibold">{client ? "Editar cliente" : "Nuevo cliente"}</h2>
          <Button type="button" variant="ghost" aria-label="Cerrar" className="size-11 shrink-0 p-0"
            disabled={saving} onClick={onClose}>
            <X size={20} aria-hidden="true" />
          </Button>
        </header>

        <fieldset ref={scrollArea} disabled={saving} className="min-h-0 min-w-0 flex-1 overflow-y-auto overscroll-contain p-4 sm:flex-auto sm:p-5">
          {message && <p role="alert" className="mb-4 break-words rounded-xl bg-red-400/10 p-3 text-sm text-red-200">{message}</p>}
          <div className="grid gap-3 sm:grid-cols-2 sm:gap-4">
            {FIELDS.map(({ name, label, options, type, autoComplete, required, wide }) => {
              const id = `client-${name}`;
              const error = errors[name];
              const props = {
                id,
                name,
                value: form[name],
                required,
                "aria-invalid": Boolean(error),
                "aria-describedby": error ? `${id}-error` : undefined,
                onChange: (event: ChangeEvent<HTMLInputElement | HTMLSelectElement | HTMLTextAreaElement>) => {
                  const value = event.target.value;
                  setForm(current => ({ ...current, [name]: value }));
                  if (error) setErrors(current => ({ ...current, [name]: "" }));
                }
              };

              return (
                <div key={name} className={`grid min-w-0 content-start gap-1.5 ${wide ? "sm:col-span-2" : ""}`}>
                  <label htmlFor={id} className="text-sm text-stone-300">
                    {label}{required && <span aria-hidden="true" className="text-red-300"> *</span>}
                  </label>
                  {options ? (
                    <Select {...props} className="min-w-0 text-base aria-[invalid=true]:border-red-400">
                      {Object.entries(options).map(([value, text]) => <option key={value} value={value}>{text}</option>)}
                    </Select>
                  ) : name === "notes" ? (
                    <textarea {...props} rows={4}
                      className="min-w-0 w-full rounded-2xl border border-white/10 bg-black/30 p-3 text-base outline-none focus:border-white/25 aria-[invalid=true]:border-red-400" />
                  ) : (
                    <Input {...props} type={type ?? "text"} inputMode={type} autoComplete={autoComplete}
                      className="min-w-0 text-base aria-[invalid=true]:border-red-400" />
                  )}
                  {error && <p id={`${id}-error`} className="break-words text-sm text-red-300">{error}</p>}
                </div>
              );
            })}
          </div>
          {form.client_type === "propietario" && (
            <section id="client-properties" aria-labelledby="client-properties-title" className="mt-4 grid min-w-0 gap-2 border-t border-white/10 pt-4">
              <h3 id="client-properties-title" className="font-semibold">Propiedades</h3>
              <PropertyPicker label="Agregar una propiedad" value={null} error={errors.property_ids}
                excluded={form.owned_properties} onChange={property => {
                  if (!property) return;
                  const { id, address, operation_type, status } = property;
                  setForm(current => current.owned_properties.some(item => item.id === id) ? current : {
                    ...current,
                    owned_properties: [...current.owned_properties, { id, address, operation_type, status }]
                  });
                  setErrors(current => ({ ...current, property_ids: "" }));
                }} />
              {form.owned_properties.length > 0 && (
                <ul className="divide-y divide-white/10 rounded-xl border border-white/10">
                  {form.owned_properties.map(property => (
                    <li key={property.id} className="flex min-w-0 items-center justify-between gap-2 pl-3">
                      <span className="min-w-0 text-sm [overflow-wrap:anywhere]">{property.address}</span>
                      <Button type="button" variant="ghost" className="size-11 shrink-0 p-0"
                        aria-label={`Quitar ${property.address}`} onClick={() => {
                          setForm(current => ({ ...current, owned_properties: current.owned_properties.filter(item => item.id !== property.id) }));
                          setErrors(current => ({ ...current, property_ids: "" }));
                        }}><X size={16} aria-hidden="true" /></Button>
                    </li>
                  ))}
                </ul>
              )}
            </section>
          )}
        </fieldset>

        <footer className="flex shrink-0 justify-end gap-2 border-t border-white/10 px-4 pt-3 pb-[max(0.75rem,env(safe-area-inset-bottom))] sm:pt-4">
          <Button type="button" variant="secondary" className="min-h-11 flex-1 sm:flex-none" disabled={saving} onClick={onClose}>Cancelar</Button>
          <Button type="submit" className="min-h-11 flex-1 disabled:opacity-60 sm:flex-none" disabled={saving}>
            {saving ? "Guardando…" : "Guardar"}
          </Button>
        </footer>
      </form>
    </PropertyDialog>
  );
}
