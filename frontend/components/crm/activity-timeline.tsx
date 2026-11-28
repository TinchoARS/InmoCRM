"use client";

import { useState } from "react";
import { CalendarDays, FileText, Heart, Mail, MessageCircle, Handshake, Link2, Link2Off, Phone, Share2, Trash2, Users, type LucideIcon } from "lucide-react";
import { useCurrentUser } from "@/components/current-user";
import { DeleteConfirmation } from "@/components/properties/delete-confirmation";
import { Button } from "@/components/ui/button";
import { deleteActivity } from "@/lib/crm-api";
import { ACTIVITY_KIND_LABELS, type Activity, type ActivityKind } from "@/types/crm";
import { formatDateTime } from "./format";

const activityIcons: Record<ActivityKind, LucideIcon> = {
  nota: FileText,
  llamada: Phone,
  whatsapp: MessageCircle,
  email: Mail,
  reunion: Users,
  interes_agregado: Heart,
  interes_actualizado: Heart,
  interes_eliminado: Heart,
  visita_programada: CalendarDays,
  visita_actualizada: CalendarDays,
  visita_eliminada: CalendarDays,
  propuesta_creada: Handshake,
  propuesta_actualizada: Handshake,
  propuesta_eliminada: Handshake,
  cliente_compartido: Share2,
  propietario_asignado: Link2,
  propietario_quitado: Link2Off
};

export function ActivityTimeline({ activities, onChanged, hasMore = false, onLoadMore, loading = false }: {
  activities: Activity[];
  onChanged: () => void;
  hasMore?: boolean;
  onLoadMore?: () => void;
  loading?: boolean;
}) {
  const currentUser = useCurrentUser();
  const [deleting, setDeleting] = useState<Activity>();
  return <div className="grid min-w-0 gap-3">
    {activities.length === 0 && <p role="status" className="text-sm text-stone-300">
      {loading ? "Cargando historial…" : "Todavía no hay actividades."}
    </p>}
    <ol className="min-w-0 space-y-1">
      {activities.map(activity => {
        const Icon = activityIcons[activity.kind];
        const canDelete = activity.is_manual && (currentUser.isAdmin || activity.user?.id === Number(currentUser.id));
        return <li key={activity.id} className="relative grid min-w-0 grid-cols-[2.25rem_minmax(0,1fr)] gap-2 pb-3
          before:absolute before:bottom-0 before:left-[1.0625rem] before:top-9 before:w-px before:bg-white/15 last:before:hidden">
          <span className="flex size-9 items-center justify-center rounded-full border border-white/10 bg-[#182029] text-stone-200">
            <Icon size={16} aria-hidden="true" />
          </span>
          <div className="min-w-0 rounded-2xl border border-white/10 bg-white/5 p-3 [overflow-wrap:anywhere]">
            <div className="flex flex-wrap items-center justify-between gap-x-2">
              <p className="font-semibold">{ACTIVITY_KIND_LABELS[activity.kind]}</p>
              {canDelete && <Button type="button" variant="ghost" className="size-11 p-0 text-red-300" aria-label="Borrar actividad"
                onClick={() => setDeleting(activity)}><Trash2 size={16} aria-hidden="true" /></Button>}
            </div>
            <p className="whitespace-pre-wrap text-sm text-stone-200">{activity.description}</p>
            <p className="mt-2 text-xs text-stone-400">
              {activity.user?.name ?? "Autor sin identificar"} · <time dateTime={activity.occurred_at}>{formatDateTime(activity.occurred_at)}</time>
            </p>
          </div>
        </li>;
      })}
    </ol>
    {hasMore && onLoadMore && <Button type="button" variant="secondary" className="min-h-11 justify-self-center"
      disabled={loading} onClick={onLoadMore}>{loading ? "Cargando…" : "Cargar más"}</Button>}
    {deleting && <DeleteConfirmation title="Borrar actividad"
      description="¿Querés borrar esta actividad? Esta acción no se puede deshacer."
      onClose={() => setDeleting(undefined)} onConfirm={async () => {
        await deleteActivity(deleting.id);
        onChanged();
      }} />}
  </div>;
}
