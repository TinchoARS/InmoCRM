"use client";

import { useEffect, useState } from "react";
import { useCurrentUser } from "@/components/current-user";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Select } from "@/components/ui/select";
import { createVisit, isVisitConflict, updateVisit } from "@/lib/crm-api";
import { fetchUserOptions } from "@/lib/users-api";
import { VISIT_DURATION_OPTIONS, type ClientRef, type PropertyRef, type UserRef, type Visit, type VisitConflict, type VisitPayload } from "@/types/crm";
import { CrmDialog, useCrmMutation, type DialogCallbacks } from "./crm-dialog";
import { formatDateTime, toIsoFromLocal, toLocalDateInputs } from "./format";
import { Field, FieldError, PairFields, textareaClass, type FixedPair } from "./form-fields";

export function VisitFormDialog({ visit, onClose, onChanged, ...fixed }: FixedPair & DialogCallbacks & {
  visit?: Visit;
}) {
  const currentUser = useCurrentUser();
  const [client, setClient] = useState<ClientRef | null>(null);
  const [property, setProperty] = useState<PropertyRef | null>(null);
  const [date, setDate] = useState(() => toLocalDateInputs(visit?.scheduled_at ?? new Date().toISOString()).date);
  const [time, setTime] = useState(() => visit ? toLocalDateInputs(visit.scheduled_at).time : "");
  const [duration, setDuration] = useState(visit?.duration_minutes ?? 60);
  const [notes, setNotes] = useState(visit?.notes ?? "");
  const [assignedTo, setAssignedTo] = useState(visit ? visit.assigned_to?.id ?? 0 : Number(currentUser.id));
  const [users, setUsers] = useState<UserRef[]>([]);
  const [usersStatus, setUsersStatus] = useState<"loading" | "ready" | "error">("loading");
  const [usersAttempt, setUsersAttempt] = useState(0);
  const [conflict, setConflict] = useState<{ body: VisitConflict; payload: VisitPayload }>();
  const { saving, message, errors, setErrors, clearErrors, run } = useCrmMutation();
  const fallbackUser = visit ? visit.assigned_to : { id: Number(currentUser.id), name: currentUser.name };
  const options = fallbackUser && !users.some(user => user.id === fallbackUser.id) ? [fallbackUser, ...users] : users;
  const originalDuration = visit?.duration_minutes;
  const durations = originalDuration && !VISIT_DURATION_OPTIONS.some(option => option === originalDuration)
    ? [...VISIT_DURATION_OPTIONS, originalDuration].sort((a, b) => a - b) : VISIT_DURATION_OPTIONS;

  useEffect(() => {
    let active = true;
    fetchUserOptions().then(result => {
      if (active) {
        setUsers(result);
        setUsersStatus("ready");
      }
    }).catch(() => { if (active) setUsersStatus("error"); });
    return () => { active = false; };
  }, [usersAttempt]);

  function save(payload: VisitPayload, allowOverlap = false) {
    setConflict(undefined);
    const { client_id, property_id, assigned_to_id, ...changes } = payload;
    void run(() => visit
      ? updateVisit(visit.id, {
          ...changes,
          assigned_to_id: assigned_to_id === visit.assigned_to?.id ? undefined : assigned_to_id,
          allow_overlap: allowOverlap
        })
      : createVisit({ ...payload, allow_overlap: allowOverlap }),
    () => { onChanged(); onClose(); },
    error => {
      if (!isVisitConflict(error)) return false;
      setConflict({ body: error.body, payload });
      return true;
    });
  }

  function submit() {
    setConflict(undefined);
    clearErrors();
    const clientId = visit?.client.id ?? fixed.clientId ?? client?.id;
    const propertyId = visit?.property.id ?? fixed.propertyId ?? property?.id;
    if (!clientId || !propertyId) {
      setErrors({
        client_id: clientId ? "" : "Elegí un cliente.",
        property_id: propertyId ? "" : "Elegí una propiedad."
      });
      return;
    }
    const previous = visit && toLocalDateInputs(visit.scheduled_at);
    if (time && time !== previous?.time && Number(time.slice(3)) % 15 !== 0) {
      setErrors({ scheduled_at: "Elegí una hora en intervalos de 15 minutos." });
      return;
    }
    let scheduledAt: string;
    try {
      scheduledAt = previous?.date === date && previous.time === time && visit
        ? visit.scheduled_at : toIsoFromLocal(date, time);
    } catch {
      setErrors({ scheduled_at: "Ingresá un día y una hora válidos." });
      return;
    }
    save({
      client_id: clientId, property_id: propertyId, scheduled_at: scheduledAt,
      duration_minutes: duration, assigned_to_id: assignedTo || undefined, notes: notes.trim() || null
    });
  }

  return <CrmDialog title={visit ? "Reprogramar visita" : "Agendar visita"} onClose={onClose} noValidate
    onSubmit={submit} saving={saving} message={message} submitLabel={visit ? "Guardar" : "Agendar"}>
    <PairFields clientId={visit?.client.id ?? fixed.clientId} propertyId={visit?.property.id ?? fixed.propertyId}
      clientName={visit?.client.name ?? fixed.clientName} propertyAddress={visit?.property.address ?? fixed.propertyAddress}
      client={client} property={property}
      onClientChange={value => { setClient(value); setConflict(undefined); }}
      onPropertyChange={value => { setProperty(value); setConflict(undefined); }} errors={errors} />
    <div className="grid min-w-0 grid-cols-2 gap-2">
      <Field label="Día" error={errors.scheduled_at}>
        <Input type="date" required value={date} className="min-w-0 px-2 text-base"
          onChange={event => { setDate(event.target.value); setConflict(undefined); }} />
      </Field>
      <Field label="Hora" error={errors.scheduled_at}>
        <Input type="time" required step={900} value={time} className="min-w-0 px-2 text-base"
          onChange={event => { setTime(event.target.value); setConflict(undefined); }} />
      </Field>
    </div>
    <Field label="Duración" error={errors.duration_minutes}>
      <Select value={duration} className="min-w-0 text-base"
        onChange={event => { setDuration(Number(event.target.value)); setConflict(undefined); }}>
        {durations.map(option => <option key={option} value={option}>{option} min</option>)}
      </Select>
    </Field>
    <Field label="Responsable" error={errors.assigned_to_id}>
      <Select value={assignedTo} className="min-w-0 text-base"
        onChange={event => { setAssignedTo(Number(event.target.value)); setConflict(undefined); }}>
        {visit && !visit.assigned_to && <option value={0} disabled>Sin responsable</option>}
        {options.map(user => <option key={user.id} value={user.id}>{user.name}</option>)}
      </Select>
    </Field>
    {usersStatus === "loading" && <p role="status" className="text-sm text-stone-400">Cargando responsables…</p>}
    {usersStatus === "error" && <div>
      <FieldError error="No se pudieron cargar los responsables." />
      <Button type="button" variant="ghost" className="min-h-11 px-2" onClick={() => {
        setUsersStatus("loading");
        setUsersAttempt(attempt => attempt + 1);
      }}>Reintentar</Button>
    </div>}
    <Field label="Notas" error={errors.notes}>
      <textarea className={textareaClass} rows={3} value={notes}
        onChange={event => { setNotes(event.target.value); setConflict(undefined); }} />
    </Field>
    {conflict && <section className="space-y-2 rounded-2xl border border-amber-300/30 bg-amber-300/10 p-3 text-sm text-amber-100">
      <p role="alert" className="font-semibold [overflow-wrap:anywhere]">{conflict.body.detail}</p>
      <ul className="space-y-2">
        {conflict.body.conflicts.map(item => <li key={item.id} className="[overflow-wrap:anywhere]">
          <time dateTime={item.scheduled_at}>{formatDateTime(item.scheduled_at)}</time> · {item.client.name} · {item.property.address}
        </li>)}
      </ul>
      <Button type="button" className="min-h-11" autoFocus onClick={() => save(conflict.payload, true)}>Agendar igual</Button>
    </section>}
  </CrmDialog>;
}
