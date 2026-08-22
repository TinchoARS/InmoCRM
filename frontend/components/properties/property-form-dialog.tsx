"use client";

import type { FormEvent } from "react";
import { useEffect, useState } from "react";
import { ImagePlus, X } from "lucide-react";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Select } from "@/components/ui/select";
import type { Property, PropertyFormData } from "@/types/property";
import {
  EMPTY_PROPERTY_FORM,
  PROPERTY_CURRENCY_LABELS,
  PROPERTY_OPERATION_LABELS,
  PROPERTY_STATUS_LABELS,
  PROPERTY_TYPE_LABELS
} from "@/types/property";

type PropertyFormDialogProps = {
  open: boolean;
  title: string;
  initialData?: Property | null;
  loading?: boolean;
  onClose: () => void;
  onSubmit: (data: PropertyFormData) => Promise<void>;
};

function propertyToForm(property: Property): PropertyFormData {
  return {
    title: property.title,
    address: property.address,
    city: property.city,
    operation_type: property.operation_type,
    property_type: property.property_type,
    status: property.status,
    price: property.price?.toString() ?? "",
    currency: property.currency,
    bedrooms: property.bedrooms?.toString() ?? "",
    bathrooms: property.bathrooms?.toString() ?? "",
    area_m2: property.area_m2?.toString() ?? "",
    description: property.description ?? "",
    cover_image: null
  };
}

export function PropertyFormDialog({
  open,
  title,
  initialData,
  loading = false,
  onClose,
  onSubmit
}: PropertyFormDialogProps) {
  const [form, setForm] = useState<PropertyFormData>(EMPTY_PROPERTY_FORM);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    if (open) {
      setForm(initialData ? propertyToForm(initialData) : EMPTY_PROPERTY_FORM);
      setError(null);
    }
  }, [open, initialData]);

  if (!open) {
    return null;
  }

  async function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setError(null);

    try {
      await onSubmit(form);
      onClose();
    } catch {
      setError("No se pudo guardar la propiedad. Revisá los datos e intentá de nuevo.");
    }
  }

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center overflow-y-auto bg-black/70 px-4 py-8 backdrop-blur-sm">
      <div className="w-full max-w-4xl rounded-[28px] border border-white/10 bg-[#10151b] p-6 shadow-soft">
        <div className="mb-6 flex items-center justify-between gap-4">
          <div>
            <p className="text-xs uppercase tracking-[0.28em] text-stone-400">Propiedad</p>
            <h2 className="mt-1 text-2xl font-semibold">{title}</h2>
          </div>
          <button
            type="button"
            onClick={onClose}
            className="rounded-full border border-white/10 p-2 text-stone-400 transition hover:bg-white/5 hover:text-white"
          >
            <X size={18} />
          </button>
        </div>

        <form className="grid gap-4 md:grid-cols-3" onSubmit={handleSubmit}>
          <label className="grid gap-2 text-sm text-stone-300 md:col-span-2">
            Título
            <Input
              value={form.title}
              onChange={(event) => setForm((current) => ({ ...current, title: event.target.value }))}
              required
            />
          </label>

          <label className="grid gap-2 text-sm text-stone-300">
            Operación
            <Select
              value={form.operation_type}
              onChange={(event) =>
                setForm((current) => ({
                  ...current,
                  operation_type: event.target.value as PropertyFormData["operation_type"]
                }))
              }
            >
              {Object.entries(PROPERTY_OPERATION_LABELS).map(([value, label]) => (
                <option key={value} value={value}>
                  {label}
                </option>
              ))}
            </Select>
          </label>

          <label className="grid gap-2 text-sm text-stone-300 md:col-span-2">
            Dirección
            <Input
              value={form.address}
              onChange={(event) => setForm((current) => ({ ...current, address: event.target.value }))}
              required
            />
          </label>

          <label className="grid gap-2 text-sm text-stone-300">
            Ciudad
            <Input
              value={form.city}
              onChange={(event) => setForm((current) => ({ ...current, city: event.target.value }))}
              required
            />
          </label>

          <label className="grid gap-2 text-sm text-stone-300">
            Tipo
            <Select
              value={form.property_type}
              onChange={(event) =>
                setForm((current) => ({
                  ...current,
                  property_type: event.target.value as PropertyFormData["property_type"]
                }))
              }
            >
              {Object.entries(PROPERTY_TYPE_LABELS).map(([value, label]) => (
                <option key={value} value={value}>
                  {label}
                </option>
              ))}
            </Select>
          </label>

          <label className="grid gap-2 text-sm text-stone-300">
            Estado
            <Select
              value={form.status}
              onChange={(event) =>
                setForm((current) => ({
                  ...current,
                  status: event.target.value as PropertyFormData["status"]
                }))
              }
            >
              {Object.entries(PROPERTY_STATUS_LABELS).map(([value, label]) => (
                <option key={value} value={value}>
                  {label}
                </option>
              ))}
            </Select>
          </label>

          <label className="grid gap-2 text-sm text-stone-300">
            Moneda
            <Select
              value={form.currency}
              onChange={(event) =>
                setForm((current) => ({
                  ...current,
                  currency: event.target.value as PropertyFormData["currency"]
                }))
              }
            >
              {Object.entries(PROPERTY_CURRENCY_LABELS).map(([value, label]) => (
                <option key={value} value={value}>
                  {label}
                </option>
              ))}
            </Select>
          </label>

          <label className="grid gap-2 text-sm text-stone-300">
            Precio
            <Input
              type="number"
              min="0"
              value={form.price}
              onChange={(event) => setForm((current) => ({ ...current, price: event.target.value }))}
            />
          </label>

          <label className="grid gap-2 text-sm text-stone-300">
            Dormitorios
            <Input
              type="number"
              min="0"
              value={form.bedrooms}
              onChange={(event) => setForm((current) => ({ ...current, bedrooms: event.target.value }))}
            />
          </label>

          <label className="grid gap-2 text-sm text-stone-300">
            Baños
            <Input
              type="number"
              min="0"
              value={form.bathrooms}
              onChange={(event) => setForm((current) => ({ ...current, bathrooms: event.target.value }))}
            />
          </label>

          <label className="grid gap-2 text-sm text-stone-300">
            Superficie m2
            <Input
              type="number"
              min="0"
              value={form.area_m2}
              onChange={(event) => setForm((current) => ({ ...current, area_m2: event.target.value }))}
            />
          </label>

          <label className="grid gap-2 text-sm text-stone-300 md:col-span-3">
            Imagen principal
            <span className="flex min-h-16 cursor-pointer items-center gap-3 rounded-2xl border border-dashed border-white/15 bg-black/20 px-4 py-3 transition hover:border-white/30">
              <ImagePlus size={18} className="text-stone-400" />
              <span className="text-sm text-stone-400">
                {form.cover_image ? form.cover_image.name : "Seleccionar JPG, PNG o WEBP"}
              </span>
              <input
                type="file"
                accept="image/jpeg,image/png,image/webp"
                className="sr-only"
                onChange={(event) =>
                  setForm((current) => ({
                    ...current,
                    cover_image: event.target.files?.[0] ?? null
                  }))
                }
              />
            </span>
          </label>

          <label className="grid gap-2 text-sm text-stone-300 md:col-span-3">
            Descripción
            <textarea
              value={form.description}
              onChange={(event) => setForm((current) => ({ ...current, description: event.target.value }))}
              rows={4}
              className="w-full rounded-2xl border border-white/10 bg-black/30 px-4 py-3 text-sm text-white outline-none transition placeholder:text-stone-500 focus:border-white/25"
            />
          </label>

          {error ? <p className="text-sm text-red-300 md:col-span-3">{error}</p> : null}

          <div className="flex justify-end gap-3 md:col-span-3">
            <Button type="button" variant="secondary" onClick={onClose}>
              Cancelar
            </Button>
            <Button type="submit" disabled={loading}>
              {loading ? "Guardando..." : "Guardar"}
            </Button>
          </div>
        </form>
      </div>
    </div>
  );
}
