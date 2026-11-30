"use client";

import { useState } from "react";
import { CalendarCheck } from "lucide-react";
import { useCurrentUser } from "@/components/current-user";
import { DeleteConfirmation } from "@/components/properties/delete-confirmation";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card } from "@/components/ui/card";
import { deleteVisit, updateVisit } from "@/lib/crm-api";
import { VISIT_STATUS_LABELS, type Visit } from "@/types/crm";
import { CrmDialog, useCrmMutation } from "./crm-dialog";
import { formatDay, formatTime } from "./format";
import { Field, textareaClass } from "./form-fields";
import { RecordLinks, RecordNotes, type RecordVisibility } from "./record-details";
import { VisitFormDialog } from "./visit-form-dialog";

type Action = "complete" | "cancel" | "reschedule" | "delete";

export function VisitCard({ visit, onChanged, ...visibility }: RecordVisibility & {
  visit: Visit;
  onChanged: () => void;
}) {
  const { isAdmin } = useCurrentUser();
  const canUpdate = visit.can_edit && visit.status === "programada";
  const [action, setAction] = useState<Action>();
  const [feedback, setFeedback] = useState("");
  const mutation = useCrmMutation();
  const close = () => { setAction(undefined); mutation.clearErrors(); };

  return <Card className="grid min-w-0 gap-3 p-3 sm:p-4">
    <div className="flex flex-wrap items-start justify-between gap-2">
      <time dateTime={visit.scheduled_at} className="flex min-w-0 flex-wrap items-baseline gap-x-2 gap-y-1 font-semibold tabular-nums">
        <span className="text-xl">{formatDay(visit.scheduled_at)}</span>
        <span className="text-2xl">{formatTime(visit.scheduled_at)}</span>
        <span className="text-sm font-normal text-subtle">{visit.duration_minutes} min</span>
      </time>
      <Badge className={visit.status === "programada" ? "bg-ocean-soft text-ocean" : ""}>{VISIT_STATUS_LABELS[visit.status]}</Badge>
    </div>
    <RecordLinks client={visit.client} property={visit.property} {...visibility} />
    <p className="text-sm text-secondary [overflow-wrap:anywhere]">Responsable · {visit.assigned_to?.name ?? "Sin asignar"}</p>
    {visit.google_synced && <p className="flex items-center gap-1.5 text-xs text-success">
      <CalendarCheck size={14} className="shrink-0" aria-hidden="true" /> En Google Calendar
    </p>}
    {visit.google_sync_error && <p className="text-xs text-honey [overflow-wrap:anywhere]">
      {visit.google_sync_error}
    </p>}
    <RecordNotes value={visit.notes} />
    <RecordNotes label="Resultado" value={visit.feedback} />
    {!action && mutation.message && <p role="alert" className="break-words text-sm text-danger">{mutation.message}</p>}
    {(canUpdate || isAdmin) && <div className="flex flex-wrap gap-2 border-t border-line pt-2">
      {canUpdate && <>
        <Button type="button" variant="secondary" className="min-h-11 px-3" disabled={mutation.saving}
          onClick={() => { setFeedback(visit.feedback ?? ""); setAction("complete"); }}>Realizada</Button>
        <Button type="button" variant="secondary" className="min-h-11 px-3" disabled={mutation.saving}
          onClick={() => void mutation.run(() => updateVisit(visit.id, { status: "no_asistio" }), onChanged)}>No asistió</Button>
        <Button type="button" variant="secondary" className="min-h-11 px-3" disabled={mutation.saving}
          onClick={() => setAction("cancel")}>Cancelar</Button>
        <Button type="button" variant="secondary" className="min-h-11 px-3" disabled={mutation.saving}
          onClick={() => setAction("reschedule")}>Reprogramar</Button>
      </>}
      {isAdmin && <Button type="button" variant="ghost" className="min-h-11 px-3 text-danger" disabled={mutation.saving}
        onClick={() => setAction("delete")}>Eliminar</Button>}
    </div>}
    {canUpdate && action === "reschedule" && <VisitFormDialog visit={visit} onClose={close} onChanged={onChanged} />}
    {canUpdate && action === "complete" && <CrmDialog title="Marcar visita realizada" onClose={close} submitLabel="Marcar realizada"
      saving={mutation.saving} message={mutation.message} onSubmit={() => {
        void mutation.run(() => updateVisit(visit.id, { status: "realizada", feedback: feedback.trim() || null }),
          () => { onChanged(); close(); });
      }}>
      <Field label="Resultado (opcional)" error={mutation.errors.feedback}>
        <textarea className={textareaClass} rows={4} value={feedback} onChange={event => setFeedback(event.target.value)} />
      </Field>
    </CrmDialog>}
    {canUpdate && action === "cancel" && <CrmDialog title="Cancelar visita" onClose={close} submitLabel="Cancelar visita"
      saving={mutation.saving} message={mutation.message} onSubmit={() => {
        void mutation.run(() => updateVisit(visit.id, { status: "cancelada" }), () => { onChanged(); close(); });
      }}>
      <p className="text-secondary">¿Querés cancelar esta visita?</p>
    </CrmDialog>}
    {action === "delete" && isAdmin && <DeleteConfirmation title="Eliminar visita"
      description="¿Querés eliminar esta visita? Esta acción no se puede deshacer." onClose={close}
      onConfirm={async () => { await deleteVisit(visit.id); onChanged(); }} />}
  </Card>;
}
