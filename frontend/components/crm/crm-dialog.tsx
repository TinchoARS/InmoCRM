"use client";

import { useId, useRef, useState, type FormEvent, type ReactNode } from "react";
import { X } from "lucide-react";
import { PropertyDialog } from "@/components/properties/property-dialog";
import { Button } from "@/components/ui/button";
import { ApiError } from "@/lib/http";

export function useCrmMutation() {
  const inFlight = useRef(false);
  const [saving, setSaving] = useState(false);
  const [message, setMessage] = useState("");
  const [errors, setErrors] = useState<Record<string, string>>({});

  function clearErrors() {
    setMessage("");
    setErrors({});
  }

  async function run(action: () => Promise<unknown>, onSuccess: () => void, onError?: (error: unknown) => boolean) {
    if (inFlight.current) return;
    inFlight.current = true;
    setSaving(true);
    clearErrors();
    try {
      await action();
    } catch (cause) {
      if (!onError?.(cause)) {
        setMessage(cause instanceof ApiError ? cause.message : "No se pudo completar la operación. Intentá de nuevo.");
        if (cause instanceof ApiError) setErrors(cause.fieldErrors);
      }
      return;
    } finally {
      inFlight.current = false;
      setSaving(false);
    }
    onSuccess();
  }

  return { saving, message, errors, setErrors, clearErrors, run };
}

export function CrmDialog({ title, onClose, onSubmit, saving, message, children, submitLabel = "Guardar", submitDisabled, noValidate }: {
  title: string;
  onClose: () => void;
  onSubmit: () => void;
  saving: boolean;
  message?: string;
  children: ReactNode;
  submitLabel?: string;
  submitDisabled?: boolean;
  noValidate?: boolean;
}) {
  const id = useId();

  function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (!saving && !submitDisabled) onSubmit();
  }

  return <PropertyDialog titleId={id} onClose={() => { if (!saving) onClose(); }}
    className="h-dvh max-h-dvh w-full max-w-none sm:h-auto sm:max-h-[90dvh] sm:max-w-lg sm:rounded-3xl sm:border sm:border-line">
    <form onSubmit={submit} noValidate={noValidate} className="flex h-full max-h-[inherit] min-w-0 flex-col">
      <header className="flex shrink-0 items-center justify-between gap-2 border-b border-line px-4 py-2">
        <h2 id={id} className="text-xl font-semibold">{title}</h2>
        <Button type="button" variant="ghost" aria-label="Cerrar" className="size-11 shrink-0 p-0"
          onClick={onClose} disabled={saving}><X size={20} aria-hidden="true" /></Button>
      </header>
      <fieldset disabled={saving} className="min-h-0 min-w-0 flex-1 space-y-3 overflow-y-auto overscroll-contain p-4">
        {message && <p role="alert" className="break-words rounded-xl bg-danger-soft p-3 text-sm text-danger">{message}</p>}
        {children}
      </fieldset>
      <footer className="flex shrink-0 justify-end gap-2 border-t border-line px-4 pt-3 pb-[max(0.75rem,env(safe-area-inset-bottom))]">
        <Button type="button" variant="secondary" className="min-h-11 flex-1 sm:flex-none" onClick={onClose} disabled={saving}>Volver</Button>
        <Button type="submit" className="min-h-11 flex-1 disabled:opacity-60 sm:flex-none" disabled={saving || submitDisabled}>
          {saving ? "Guardando…" : submitLabel}
        </Button>
      </footer>
    </form>
  </PropertyDialog>;
}

export type DialogCallbacks = { onClose: () => void; onChanged: () => void };
