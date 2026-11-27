"use client";

import { useState } from "react";
import { Button } from "@/components/ui/button";
import { ApiError } from "@/lib/http";
import { PropertyDialog } from "./property-dialog";

export function DeleteConfirmation({ title, description, onConfirm, onClose }: {
  title: string;
  description: string;
  onConfirm: () => Promise<void>;
  onClose: () => void;
}) {
  const [pending, setPending] = useState(false);
  const [error, setError] = useState("");

  async function confirm() {
    if (pending) return;
    setPending(true);
    setError("");
    try {
      await onConfirm();
      onClose();
    } catch (cause) {
      setError(cause instanceof ApiError ? cause.message : "No se pudo completar la operación. Intentá de nuevo.");
      setPending(false);
    }
  }

  return (
    <PropertyDialog titleId="delete-title" className="w-[calc(100%-2rem)] max-w-sm rounded-3xl border border-white/10"
      onClose={() => { if (!pending) onClose(); }}>
      <div className="space-y-4 break-words p-5">
        <h2 id="delete-title" className="text-xl font-semibold">{title}</h2>
        <p className="text-sm text-stone-300">{description}</p>
        {error && <p role="alert" className="text-sm text-red-300">{error}</p>}
        <div className="flex justify-end gap-2">
          <Button variant="secondary" disabled={pending} onClick={onClose}>Cancelar</Button>
          <Button className="bg-red-200 text-red-950" disabled={pending} onClick={confirm}>{pending ? "Eliminando…" : "Eliminar"}</Button>
        </div>
      </div>
    </PropertyDialog>
  );
}
