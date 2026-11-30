"use client";

import { useEffect, useState } from "react";
import { Calendar, ChevronDown, X } from "lucide-react";
import { CrmDialog, useCrmMutation } from "@/components/crm/crm-dialog";
import { Button } from "@/components/ui/button";
import { Card } from "@/components/ui/card";
import { Select } from "@/components/ui/select";
import {
  disconnectGoogleCalendar,
  fetchGoogleCalendarStatus,
  startGoogleConnection,
  syncGoogleCalendar,
  updateGoogleReminders
} from "@/lib/google-calendar-api";
import { ApiError } from "@/lib/http";
import { REMINDER_OPTIONS, reminderLabel, type GoogleCalendarStatus } from "@/types/google-calendar";

export function GoogleCalendarCard({ onChanged }: { onChanged: () => void }) {
  const [calendar, setCalendar] = useState<GoogleCalendarStatus>();
  const [loadError, setLoadError] = useState("");
  const [attempt, setAttempt] = useState(0);
  const [connecting, setConnecting] = useState(false);
  const [confirming, setConfirming] = useState(false);
  const [notice, setNotice] = useState("");
  const mutation = useCrmMutation();

  useEffect(() => {
    let active = true;
    fetchGoogleCalendarStatus().then(status => {
      if (active) setCalendar(status);
    }).catch((error: unknown) => {
      if (active) setLoadError(error instanceof ApiError ? error.message : "No se pudo consultar Google Calendar.");
    });
    return () => { active = false; };
  }, [attempt]);

  if (!calendar) {
    return loadError ? <div className="flex flex-wrap items-center gap-2">
      <p role="alert" className="min-w-0 text-sm text-red-200 [overflow-wrap:anywhere]">{loadError}</p>
      <Button type="button" variant="secondary" className="min-h-11" onClick={() => {
        setLoadError("");
        setAttempt(value => value + 1);
      }}>Reintentar</Button>
    </div> : <p role="status" className="text-sm text-stone-400">Consultando Google Calendar…</p>;
  }

  if (!calendar.enabled) {
    return <p className="text-sm text-stone-400">La sincronización con Google Calendar no está configurada en el servidor.</p>;
  }

  const revoked = calendar.status === "revocado";
  const connected = calendar.connected && !revoked;
  const availableReminders = REMINDER_OPTIONS.filter(option => !calendar.reminder_minutes.includes(option.minutes));

  function connect() {
    setNotice("");
    void mutation.run(async () => {
      setConnecting(true);
      window.location.assign(await startGoogleConnection());
    }, () => {}, () => {
      setConnecting(false);
      return false;
    });
  }

  function saveReminders(minutes: number[]) {
    setNotice("");
    void mutation.run(async () => {
      const result = await updateGoogleReminders(minutes);
      setCalendar(result);
      setNotice(result.failed > 0 ? `Avisos guardados. ${result.failed} visitas con error.` : "Avisos guardados.");
    }, onChanged);
  }

  function sync() {
    setNotice("");
    void mutation.run(async () => {
      const result = await syncGoogleCalendar();
      setCalendar(result);
      setNotice(`Listo: ${result.synced} visitas sincronizadas${result.failed > 0 ? `. ${result.failed} con error` : ""}.`);
    }, onChanged);
  }

  function disconnect() {
    setNotice("");
    void mutation.run(async () => {
      await disconnectGoogleCalendar();
      setCalendar({
        enabled: true, connected: false, status: null, google_email: null,
        reminder_minutes: [], last_error: null, connected_at: null
      });
    }, () => {
      setConfirming(false);
      onChanged();
    });
  }

  return <Card className="min-w-0 px-3">
    <details className="group">
      <summary className="flex min-h-11 cursor-pointer list-none items-center gap-2 py-2 [&::-webkit-details-marker]:hidden">
        <Calendar size={17} className="shrink-0 text-stone-300" aria-hidden="true" />
        <span className="flex min-w-0 flex-1 flex-wrap items-baseline gap-x-2 text-sm">
          <span className="font-medium">Google Calendar</span>
          <span className={revoked ? "text-xs text-amber-200" : "text-xs text-stone-300"}>
            {revoked ? "Acceso revocado" : connected ? "Conectado" : "Sin conectar"}
          </span>
        </span>
        <ChevronDown size={16} className="shrink-0 text-stone-300 group-open:rotate-180" aria-hidden="true" />
      </summary>
      <div className="grid min-w-0 gap-3 border-t border-white/10 py-3">
        {connected ? <>
          <p className="text-sm text-stone-200 [overflow-wrap:anywhere]">Conectado como {calendar.google_email}</p>
          <div className="grid min-w-0 gap-2">
            <h2 className="text-sm font-medium">Avisos</h2>
            <ul className="flex flex-wrap gap-2">
              {calendar.reminder_minutes.map(minutes => <li key={minutes}
                className="inline-flex max-w-full items-center rounded-2xl border border-white/10 bg-white/5 pl-3 text-sm">
                {reminderLabel(minutes)}
                <Button type="button" variant="ghost" className="size-11 shrink-0 p-0"
                  aria-label={`Quitar aviso de ${reminderLabel(minutes)}`} disabled={mutation.saving}
                  onClick={() => saveReminders(calendar.reminder_minutes.filter(value => value !== minutes))}>
                  <X size={16} aria-hidden="true" />
                </Button>
              </li>)}
            </ul>
            <Select aria-label="Agregar aviso" value="" className="min-h-11 min-w-0 text-base sm:max-w-xs"
              disabled={mutation.saving || calendar.reminder_minutes.length >= 5 || availableReminders.length === 0}
              onChange={event => saveReminders([...calendar.reminder_minutes, Number(event.target.value)])}>
              <option value="" disabled>{calendar.reminder_minutes.length >= 5 ? "Máximo de 5 avisos" : "Agregar aviso"}</option>
              {availableReminders.map(({ minutes, label }) => <option key={minutes} value={minutes}>{label}</option>)}
            </Select>
          </div>
          <div className="flex flex-wrap gap-2">
            <Button type="button" variant="secondary" className="min-h-11" disabled={mutation.saving}
              onClick={sync}>Sincronizar ahora</Button>
            <Button type="button" variant="ghost" className="min-h-11 text-red-200" disabled={mutation.saving}
              onClick={() => { mutation.clearErrors(); setConfirming(true); }}>Desconectar</Button>
          </div>
        </> : <>
          {revoked
            ? <p role="alert" className="text-sm text-amber-200 [overflow-wrap:anywhere]">
              {calendar.last_error ?? "Google revocó el acceso a tu calendario."}
            </p>
            : <p className="text-sm text-stone-300">Conectá tu Google Calendar y tus visitas aparecen solas, con aviso en el celular.</p>}
          <Button type="button" className="min-h-11 justify-self-start" disabled={connecting}
            onClick={connect}>{connecting ? "Abriendo Google…" : revoked ? "Volver a conectar" : "Conectar Google Calendar"}</Button>
        </>}
        {notice && <p role="status" className="text-sm text-stone-200">{notice}</p>}
        {!confirming && mutation.message && <p role="alert" className="text-sm text-red-200 [overflow-wrap:anywhere]">{mutation.message}</p>}
      </div>
    </details>
    {confirming && <CrmDialog title="Desconectar Google Calendar" submitLabel="Desconectar"
      saving={mutation.saving} message={mutation.message} onSubmit={disconnect}
      onClose={() => { setConfirming(false); mutation.clearErrors(); }}>
      <p className="text-stone-300">Se van a borrar de tu Google Calendar los eventos de tus próximas visitas.</p>
    </CrmDialog>}
  </Card>;
}
