"use client";

import { useCallback, useState } from "react";
import { ActivityTimeline } from "@/components/crm/activity-timeline";
import { Field } from "@/components/crm/form-fields";
import { LoadError, PagedList } from "@/components/crm/paged-list";
import { useCrmPages } from "@/components/crm/use-crm-pages";
import { Card } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { Select } from "@/components/ui/select";
import { useUserOptions } from "@/components/users/use-user-options";
import { toIsoFromLocal } from "@/components/crm/format";
import { fetchActivities } from "@/lib/crm-api";
import { fetchUsers } from "@/lib/users-api";
import { ACTIVITY_KIND_LABELS, type ActivityKind } from "@/types/crm";

const descriptions: Partial<Record<ActivityKind, string>> = {
  interes_agregado: "Agregado",
  interes_actualizado: "Actualizado",
  interes_eliminado: "Eliminado",
  visita_programada: "Programada",
  visita_actualizada: "Actualizada",
  visita_eliminada: "Eliminada",
  propuesta_creada: "Creada",
  propuesta_actualizada: "Actualizada",
  propuesta_eliminada: "Eliminada",
  propietario_asignado: "Asignado",
  propietario_quitado: "Quitado",
  cliente_creado: "Creado",
  cliente_reasignado: "Cambio de dueño",
  cliente_actualizado: "Actualizado",
  cliente_eliminado: "Eliminado",
  propiedad_creada: "Creada",
  propiedad_actualizada: "Actualizada",
  propiedad_eliminada: "Eliminada"
};

const DAY_MS = 24 * 60 * 60 * 1000;

/** Inicio del día (o del siguiente) en hora de Buenos Aires, como se muestran las actividades. */
function localDayBoundary(value: string, nextDay = false) {
  if (!value) return undefined;
  const start = new Date(toIsoFromLocal(value, "00:00"));
  return new Date(start.getTime() + (nextDay ? DAY_MS : 0)).toISOString();
}

/** El filtro de auditoría incluye a los usuarios desactivados: sus actividades siguen en el historial. */
async function fetchAuditUsers() {
  const users = await fetchUsers();
  return users.map(user => ({ id: user.id, name: user.is_active ? user.name : `${user.name} (inactivo)` }));
}

export function ActivityLogPanel() {
  const { users, error, retry } = useUserOptions(fetchAuditUsers);
  const [user, setUser] = useState("");
  const [kind, setKind] = useState<ActivityKind | "">("");
  const [from, setFrom] = useState("");
  const [to, setTo] = useState("");
  const rangeError = from && to && from > to ? "Elegí una fecha igual o posterior a la de inicio." : undefined;

  return <>
    <Card className="grid min-w-0 gap-3 p-4">
      <div className="grid min-w-0 gap-3 sm:grid-cols-2 lg:grid-cols-4">
        <Field label="Usuario">
          <Select className="min-w-0" value={user} disabled={!users} onChange={event => setUser(event.target.value)}>
            <option value="">Todos</option>
            {users?.map(option => <option key={option.id} value={option.id}>{option.name}</option>)}
          </Select>
        </Field>
        <Field label="Tipo">
          <Select className="min-w-0" value={kind} onChange={event => setKind(event.target.value as ActivityKind | "")}>
            <option value="">Todos</option>
            {(Object.keys(ACTIVITY_KIND_LABELS) as ActivityKind[]).map(value => (
              <option key={value} value={value}>
                {ACTIVITY_KIND_LABELS[value]}{descriptions[value] && ` · ${descriptions[value]}`}
              </option>
            ))}
          </Select>
        </Field>
        <Field label="Desde">
          <Input type="date" className="min-w-0" value={from} onChange={event => setFrom(event.target.value)} />
        </Field>
        <Field label="Hasta" error={rangeError}>
          <Input type="date" className="min-w-0" value={to} onChange={event => setTo(event.target.value)} />
        </Field>
      </div>
      {error && <LoadError message={error} onRetry={retry} />}
    </Card>
    {!rangeError && <ActivityResults key={JSON.stringify([user, kind, from, to])}
      user={user} kind={kind} from={from} to={to} />}
  </>;
}

function ActivityResults({ user, kind, from, to }: { user: string; kind: ActivityKind | ""; from: string; to: string }) {
  const loadPage = useCallback((page: number) => fetchActivities({
    page,
    user_id: user ? Number(user) : undefined,
    kind: kind || undefined,
    date_from: localDayBoundary(from),
    date_to: localDayBoundary(to, true)
  }), [user, kind, from, to]);
  const data = useCrmPages(loadPage, 0);

  return <PagedList data={data} empty="No hay actividades para estos filtros."
    renderItems={items => items.length > 0 && <ActivityTimeline activities={items} showLinks />} />;
}
