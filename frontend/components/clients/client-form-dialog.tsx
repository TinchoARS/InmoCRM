"use client";

import type { FormEvent } from "react";
import { useEffect, useState } from "react";
import { X } from "lucide-react";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Select } from "@/components/ui/select";
import type { Client, ClientFormData } from "@/types/client";
import {
  CLIENT_SOURCE_LABELS,
  CLIENT_STATUS_LABELS,
  CLIENT_TYPE_LABELS,
  EMPTY_CLIENT_FORM
} from "@/types/client";

type ClientFormDialogProps = {
  open: boolean;
  title: string;
  initialData?: Client | null;
  loading?: boolean;
  onClose: () => void;
  onSubmit: (data: ClientFormData) => Promise<void>;
};

function clientToForm(client: Client): ClientFormData {
  return {
    first_name: client.first_name,
    last_name: client.last_name,
    email: client.email ?? "",
    phone: client.phone,
    client_type: client.client_type,
    status: client.status,
    source: client.source,
    notes: client.notes ?? ""
  };
}

export function ClientFormDialog({
  open,
  title,
  initialData,
  loading = false,
  onClose,
  onSubmit
}: ClientFormDialogProps) {
  const [form, setForm] = useState<ClientFormData>(EMPTY_CLIENT_FORM);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    if (open) {
      setForm(initialData ? clientToForm(initialData) : EMPTY_CLIENT_FORM);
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
      setError("No se pudo guardar el cliente. Revisá los datos e intentá de nuevo.");
    }
  }

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/70 px-4 backdrop-blur-sm">
      <div className="w-full max-w-2xl rounded-[28px] border border-white/10 bg-[#10151b] p-6 shadow-soft">
        <div className="mb-6 flex items-center justify-between gap-4">
          <div>
            <p className="text-xs uppercase tracking-[0.28em] text-stone-400">Cliente</p>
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

        <form className="grid gap-4 md:grid-cols-2" onSubmit={handleSubmit}>
          <label className="grid gap-2 text-sm text-stone-300">
            Nombre
            <Input
              value={form.first_name}
              onChange={(event) => setForm((current) => ({ ...current, first_name: event.target.value }))}
              required
            />
          </label>

          <label className="grid gap-2 text-sm text-stone-300">
            Apellido
            <Input
              value={form.last_name}
              onChange={(event) => setForm((current) => ({ ...current, last_name: event.target.value }))}
              required
            />
          </label>

          <label className="grid gap-2 text-sm text-stone-300">
            Email
            <Input
              type="email"
              value={form.email}
              onChange={(event) => setForm((current) => ({ ...current, email: event.target.value }))}
            />
          </label>

          <label className="grid gap-2 text-sm text-stone-300">
            Teléfono
            <Input
              value={form.phone}
              onChange={(event) => setForm((current) => ({ ...current, phone: event.target.value }))}
              required
            />
          </label>

          <label className="grid gap-2 text-sm text-stone-300">
            Tipo
            <Select
              value={form.client_type}
              onChange={(event) =>
                setForm((current) => ({
                  ...current,
                  client_type: event.target.value as ClientFormData["client_type"]
                }))
              }
            >
              {Object.entries(CLIENT_TYPE_LABELS).map(([value, label]) => (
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
                  status: event.target.value as ClientFormData["status"]
                }))
              }
            >
              {Object.entries(CLIENT_STATUS_LABELS).map(([value, label]) => (
                <option key={value} value={value}>
                  {label}
                </option>
              ))}
            </Select>
          </label>

          <label className="grid gap-2 text-sm text-stone-300 md:col-span-2">
            Origen
            <Select
              value={form.source}
              onChange={(event) =>
                setForm((current) => ({
                  ...current,
                  source: event.target.value as ClientFormData["source"]
                }))
              }
            >
              {Object.entries(CLIENT_SOURCE_LABELS).map(([value, label]) => (
                <option key={value} value={value}>
                  {label}
                </option>
              ))}
            </Select>
          </label>

          <label className="grid gap-2 text-sm text-stone-300 md:col-span-2">
            Notas
            <textarea
              value={form.notes}
              onChange={(event) => setForm((current) => ({ ...current, notes: event.target.value }))}
              rows={4}
              className="w-full rounded-2xl border border-white/10 bg-black/30 px-4 py-3 text-sm text-white outline-none transition placeholder:text-stone-500 focus:border-white/25"
            />
          </label>

          {error ? <p className="text-sm text-red-300 md:col-span-2">{error}</p> : null}

          <div className="flex justify-end gap-3 md:col-span-2">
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
