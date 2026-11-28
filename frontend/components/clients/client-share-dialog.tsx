"use client";

import { useEffect, useState, type FormEvent } from "react";
import { X } from "lucide-react";
import { PropertyDialog } from "@/components/properties/property-dialog";
import { Button } from "@/components/ui/button";
import { ApiError } from "@/lib/http";
import { fetchUserOptions } from "@/lib/users-api";
import type { Client } from "@/types/client";
import type { UserRef } from "@/types/crm";

export function ClientShareDialog({ client, onClose, onSave }: {
  client: Client;
  onClose: () => void;
  onSave: (userIds: number[]) => Promise<void>;
}) {
  const [users, setUsers] = useState<UserRef[]>();
  const [selected, setSelected] = useState(() => client.shared_with.map(user => user.id));
  const [loadError, setLoadError] = useState("");
  const [saveError, setSaveError] = useState("");
  const [attempt, setAttempt] = useState(0);
  const [saving, setSaving] = useState(false);

  useEffect(() => {
    let active = true;
    fetchUserOptions().then(options => {
      if (active) setUsers(options);
    }).catch(cause => {
      if (active) setLoadError(cause instanceof ApiError ? cause.message : "No se pudieron cargar los compañeros.");
    });
    return () => { active = false; };
  }, [attempt]);

  const ownerId = client.owner?.id;
  const options = users && [...new Map([...users, ...client.shared_with]
    .filter(user => user.id !== ownerId).map(user => [user.id, user])).values()];

  async function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (!options || saving) return;
    setSaveError("");
    setSaving(true);
    try {
      await onSave(selected.filter(id => id !== ownerId));
      onClose();
    } catch (cause) {
      setSaveError(cause instanceof ApiError ? cause.message : "No se pudo compartir el cliente. Intentá de nuevo.");
    } finally {
      setSaving(false);
    }
  }

  return (
    <PropertyDialog titleId="client-share-title" onClose={() => { if (!saving) onClose(); }}
      className="max-h-[90dvh] w-[calc(100%_-_2rem)] max-w-md rounded-3xl border border-white/10">
      <form onSubmit={handleSubmit} className="flex max-h-[inherit] flex-col">
        <header className="flex items-center justify-between gap-2 border-b border-white/10 p-3">
          <h2 id="client-share-title" className="text-xl font-semibold">Compartir cliente</h2>
          <Button type="button" variant="ghost" aria-label="Cerrar" className="size-11 shrink-0 p-0"
            disabled={saving} onClick={onClose}><X size={20} aria-hidden="true" /></Button>
        </header>
        <fieldset disabled={saving} className="min-h-0 min-w-0 overflow-y-auto p-4">
          <legend className="sr-only">Compañeros con acceso al cliente</legend>
          {loadError ? (
            <div className="grid gap-2">
              <p role="alert" className="break-words text-sm text-red-300">{loadError}</p>
              <Button type="button" variant="secondary" className="min-h-11 justify-self-start" onClick={() => {
                setLoadError("");
                setAttempt(value => value + 1);
              }}>Reintentar</Button>
            </div>
          ) : !options ? <p role="status" className="text-sm text-stone-300">Cargando compañeros…</p>
            : options.length === 0 ? <p className="text-sm text-stone-300">No hay compañeros disponibles.</p>
            : (
              <ul className="divide-y divide-white/10">
                {options.map(user => (
                  <li key={user.id}>
                    <label className="flex min-h-11 cursor-pointer items-center gap-3 rounded-lg px-2 py-2 hover:bg-white/5">
                      <input type="checkbox" checked={selected.includes(user.id)} className="size-5 shrink-0 accent-emerald-400"
                        onChange={event => {
                          const checked = event.target.checked;
                          setSelected(current => checked ? [...current, user.id] : current.filter(id => id !== user.id));
                        }} />
                      <span className="min-w-0 [overflow-wrap:anywhere]">{user.name}</span>
                    </label>
                  </li>
                ))}
              </ul>
            )}
        </fieldset>
        <footer className="grid shrink-0 gap-2 border-t border-white/10 p-3">
          {saveError && <p role="alert" className="break-words text-sm text-red-300">{saveError}</p>}
          <div className="grid grid-cols-2 gap-2">
            <Button type="button" variant="secondary" className="min-h-11" disabled={saving} onClick={onClose}>Cancelar</Button>
            <Button type="submit" className="min-h-11 disabled:opacity-60" disabled={saving || !options}>
              {saving ? "Guardando…" : "Guardar"}
            </Button>
          </div>
        </footer>
      </form>
    </PropertyDialog>
  );
}
