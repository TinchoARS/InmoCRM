"use client";

import { useCallback, useEffect, useRef, useState } from "react";
import { CalendarPlus } from "lucide-react";
import { GoogleCalendarCard } from "@/components/agenda/google-calendar-card";
import { useCurrentUser } from "@/components/current-user";
import { formatDay, formatDayKey } from "@/components/crm/format";
import { LoadError, PagedList } from "@/components/crm/paged-list";
import { useCrmPages } from "@/components/crm/use-crm-pages";
import { VisitCard } from "@/components/crm/visit-card";
import { VisitFormDialog } from "@/components/crm/visit-form-dialog";
import { Button } from "@/components/ui/button";
import { Select } from "@/components/ui/select";
import { fetchVisits } from "@/lib/crm-api";
import { pullGoogleChanges } from "@/lib/google-calendar-api";
import { fetchUserOptions } from "@/lib/users-api";
import type { UserRef, Visit } from "@/types/crm";

const periods = [
  { id: "upcoming", label: "Próximas" },
  { id: "past", label: "Pasadas" }
] as const;

type Period = (typeof periods)[number]["id"];

export function AgendaPanel() {
  const currentUser = useCurrentUser();
  const ownId = Number(currentUser.id);
  const [period, setPeriod] = useState<Period>("upcoming");
  const [selectedUser, setSelectedUser] = useState<number>();
  const [users, setUsers] = useState<UserRef[]>();
  const [usersError, setUsersError] = useState(false);
  const [attempt, setAttempt] = useState(0);
  const [scheduling, setScheduling] = useState(false);
  const [refresh, setRefresh] = useState(() => ({ now: new Date().toISOString(), revision: 0 }));
  const [googleUpdateCount, setGoogleUpdateCount] = useState(0);
  const googlePull = useRef({
    active: false,
    pending: false,
    lastStartedAt: -Infinity,
    noticeTimeout: undefined as number | undefined
  });
  const assignedTo = currentUser.isAdmin ? selectedUser ?? ownId : ownId;

  useEffect(() => {
    if (!currentUser.isAdmin) return;
    let active = true;
    fetchUserOptions().then(options => {
      if (active) setUsers(options);
    }).catch(() => {
      if (active) setUsersError(true);
    });
    return () => { active = false; };
  }, [currentUser.isAdmin, attempt]);

  const refreshVisits = useCallback(() => {
    setRefresh(value => ({ now: new Date().toISOString(), revision: value.revision + 1 }));
  }, []);

  useEffect(() => {
    const pull = googlePull.current;
    pull.active = true;

    async function syncGoogleVisits() {
      const now = performance.now();
      if (pull.pending || now - pull.lastStartedAt < 30_000) return;
      pull.lastStartedAt = now;
      pull.pending = true;
      try {
        const { updated } = await pullGoogleChanges();
        if (!pull.active || updated <= 0) return;
        refreshVisits();
        setGoogleUpdateCount(updated);
        window.clearTimeout(pull.noticeTimeout);
        pull.noticeTimeout = window.setTimeout(() => setGoogleUpdateCount(0), 5_000);
      } catch {
        // La agenda sigue disponible si falla la sincronización con Google.
      } finally {
        pull.pending = false;
      }
    }

    function syncWhenVisible() {
      if (document.visibilityState === "visible") void syncGoogleVisits();
    }

    void syncGoogleVisits();
    document.addEventListener("visibilitychange", syncWhenVisible);
    window.addEventListener("focus", syncGoogleVisits);
    return () => {
      pull.active = false;
      document.removeEventListener("visibilitychange", syncWhenVisible);
      window.removeEventListener("focus", syncGoogleVisits);
      window.clearTimeout(pull.noticeTimeout);
    };
  }, [refreshVisits]);

  return <div className="grid min-w-0 gap-4">
    <header className="flex flex-wrap items-center justify-between gap-3">
      <h1 className="page-title">Agenda</h1>
      <Button type="button" className="min-h-11 gap-2" onClick={() => setScheduling(true)}>
        <CalendarPlus size={17} aria-hidden="true" /> Agendar visita
      </Button>
    </header>

    <div className="grid min-w-0 gap-3 sm:flex sm:flex-wrap sm:items-start">
      {currentUser.isAdmin && <div className="grid min-w-0 gap-2 sm:w-64">
        <label htmlFor="agenda-assignee" className="text-sm text-secondary">Responsable</label>
        <Select id="agenda-assignee" value={assignedTo} className="min-w-0"
          onChange={event => {
            setSelectedUser(Number(event.target.value));
            refreshVisits();
          }}>
          <option value={ownId}>{currentUser.name} (vos)</option>
          {users?.filter(user => user.id !== ownId).map(user =>
            <option key={user.id} value={user.id}>{user.name}</option>)}
        </Select>
        {!users && !usersError && <p role="status" className="text-sm text-subtle">Cargando responsables…</p>}
        {usersError && <LoadError message="No se pudieron cargar los responsables." onRetry={() => {
          setUsersError(false);
          setAttempt(value => value + 1);
        }} />}
      </div>}
      <fieldset className="grid min-w-0 gap-2 sm:w-64">
        <legend className="mb-2 text-sm text-secondary">Período</legend>
        <div className="grid grid-cols-2 gap-1 rounded-xl border border-line bg-surface p-1">
          {periods.map(({ id, label }) => <Button key={id} type="button" aria-pressed={period === id}
            variant={period === id ? "default" : "ghost"} className="min-w-0 rounded-lg px-2"
            onClick={() => {
              if (period === id) return;
              setPeriod(id);
              refreshVisits();
            }}>{label}</Button>)}
        </div>
      </fieldset>
    </div>

    {assignedTo === ownId && <GoogleCalendarCard onChanged={refreshVisits} />}
    {googleUpdateCount > 0 && <p role="status" className="text-sm text-secondary">
      {googleUpdateCount === 1 ? "Se actualizó 1 visita desde Google Calendar."
        : `Se actualizaron ${googleUpdateCount} visitas desde Google Calendar.`}
    </p>}
    <AgendaVisits key={`${assignedTo}-${period}`} assignedTo={assignedTo} period={period}
      now={refresh.now} revision={refresh.revision} onChanged={refreshVisits} />
    {scheduling && <VisitFormDialog onClose={() => setScheduling(false)} onChanged={refreshVisits} />}
  </div>;
}

function AgendaVisits({ assignedTo, period, now, revision, onChanged }: {
  assignedTo: number;
  period: Period;
  now: string;
  revision: number;
  onChanged: () => void;
}) {
  const today = formatDayKey(now);
  // La agenda usa la misma zona de Buenos Aires que las tarjetas.
  const startOfToday = new Date(`${today}T00:00:00-03:00`);
  const tomorrow = formatDayKey(new Date(startOfToday.getTime() + 24 * 60 * 60 * 1000).toISOString());
  const dateFrom = startOfToday.toISOString();
  const loadVisits = useCallback((page: number) => fetchVisits(period === "upcoming"
    ? { assigned_to: assignedTo, page, date_from: dateFrom, status: "programada", order: "asc" }
    : { assigned_to: assignedTo, page, date_to: now, order: "desc" }), [assignedTo, period, dateFrom, now]);
  const visits = useCrmPages(loadVisits, revision);

  function renderDays(items: Visit[]) {
    const days = new Map<string, Visit[]>();
    for (const visit of items) {
      const day = formatDayKey(visit.scheduled_at);
      const group = days.get(day);
      if (group) group.push(visit);
      else days.set(day, [visit]);
    }
    return <div className="grid min-w-0 items-start gap-4 xl:grid-cols-2">
      {Array.from(days, ([day, group]) => <section key={day} className="grid min-w-0 gap-2">
        <h2 className="justify-self-start rounded-full bg-forest-soft px-3 py-1.5 text-sm font-semibold text-forest">
          {day === today ? "Hoy" : day === tomorrow ? "Mañana" : formatDay(group[0].scheduled_at)}
        </h2>
        {group.map(visit => <VisitCard key={visit.id} visit={visit} onChanged={onChanged} />)}
      </section>)}
    </div>;
  }

  return <PagedList data={visits} renderItems={renderDays}
    empty={period === "upcoming" ? "No hay visitas próximas para este responsable." : "Todavía no hay visitas pasadas."} />;
}
