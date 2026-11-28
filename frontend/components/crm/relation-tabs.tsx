"use client";

import { useCallback, useId, useState, type KeyboardEvent, type ReactNode } from "react";
import { CalendarPlus, FileText, Handshake, Plus } from "lucide-react";
import { Button } from "@/components/ui/button";
import type { PropertyCurrency } from "@/types/property";
import { LoadError, PagedList } from "./paged-list";
import { ActivityComposer } from "./activity-composer";
import { ActivityTimeline } from "./activity-timeline";
import { InterestCard } from "./interest-card";
import { InterestFormDialog } from "./interest-form-dialog";
import { ProposalCard } from "./proposal-card";
import { ProposalFormDialog } from "./proposal-form-dialog";
import { useCrmPages } from "./use-crm-pages";
import { VisitCard } from "./visit-card";
import { VisitFormDialog } from "./visit-form-dialog";
import { fetchActivities, fetchInterests, fetchProposals, fetchVisits } from "@/lib/crm-api";

type RelationScope =
  | { clientId: number; clientName: string; propertyId?: never }
  | { propertyId: number; propertyAddress: string; propertyCurrency: PropertyCurrency; clientId?: never };

const tabs = [
  { id: "interests", label: "Intereses" },
  { id: "visits", label: "Visitas" },
  { id: "proposals", label: "Propuestas" },
  { id: "history", label: "Historial" }
] as const;

type Tab = (typeof tabs)[number]["id"];
type Action = "interest" | "visit" | "proposal" | "note";

const quickActions = [
  { action: "visit", label: "Agendar visita", icon: CalendarPlus },
  { action: "proposal", label: "Propuesta", icon: Handshake },
  { action: "note", label: "Nota", icon: FileText }
] as const;

export function RelationTabs({ refreshKey = 0, header, ...fixed }: RelationScope & {
  refreshKey?: number;
  header?: ReactNode;
}) {
  const { clientId, propertyId } = fixed;
  const isProperty = propertyId !== undefined;
  const visibility = { hideClient: !isProperty, hideProperty: isProperty };
  const uid = useId();
  const [tab, setTab] = useState<Tab>("interests");
  const [action, setAction] = useState<Action>();
  const [refresh, setRefresh] = useState(() => ({ revision: 0, cutoff: new Date().toISOString() }));
  const { revision, cutoff } = refresh;
  const loadInterests = useCallback((page: number) => fetchInterests({ client_id: clientId, property_id: propertyId, page }), [clientId, propertyId]);
  const loadUpcoming = useCallback((page: number) => fetchVisits({ client_id: clientId, property_id: propertyId, date_from: cutoff, order: "asc", page }), [clientId, propertyId, cutoff]);
  const loadPast = useCallback((page: number) => fetchVisits({ client_id: clientId, property_id: propertyId, date_to: cutoff, order: "desc", page }), [clientId, propertyId, cutoff]);
  const loadProposals = useCallback((page: number) => fetchProposals({ client_id: clientId, property_id: propertyId, page }), [clientId, propertyId]);
  const loadHistory = useCallback((page: number) => fetchActivities({ client_id: clientId, property_id: propertyId, page }), [clientId, propertyId]);
  const interests = useCrmPages(loadInterests, revision + refreshKey);
  const upcoming = useCrmPages(loadUpcoming, revision + refreshKey);
  const past = useCrmPages(loadPast, revision + refreshKey);
  const proposals = useCrmPages(loadProposals, revision + refreshKey);
  const history = useCrmPages(loadHistory, revision + refreshKey);
  const counts = {
    interests: interests.result?.total,
    visits: upcoming.result && past.result ? upcoming.result.total + past.result.total : undefined,
    proposals: proposals.result?.total,
    history: history.result?.total
  };
  const close = () => setAction(undefined);

  function reloadCrm() {
    const now = new Date().toISOString();
    setRefresh(current => ({ revision: current.revision + 1, cutoff: now }));
  }

  function navigateTabs(event: KeyboardEvent<HTMLButtonElement>, index: number) {
    const nextIndex = {
      ArrowRight: (index + 1) % tabs.length,
      ArrowLeft: (index - 1 + tabs.length) % tabs.length,
      Home: 0,
      End: tabs.length - 1
    }[event.key];
    if (nextIndex === undefined) return;
    event.preventDefault();
    const next = tabs[nextIndex].id;
    setTab(next);
    document.getElementById(`${uid}-${next}`)?.focus();
  }

  return <div className="grid min-w-0 gap-4 pb-[calc(5.5rem+env(safe-area-inset-bottom))] md:pb-0">
    {header}

    <div aria-label="Acciones de relación" role="group"
      className="fixed inset-x-0 bottom-0 z-30 grid grid-cols-3 gap-1.5 border-t border-white/15 bg-[#10151b] px-3 pt-2 pb-[max(0.5rem,env(safe-area-inset-bottom))] md:static md:order-first md:flex md:flex-wrap md:justify-end md:border-0 md:bg-transparent md:p-0">
      {quickActions.map(({ action: next, label, icon: Icon }) =>
        <Button key={next} type="button" variant={next === "visit" ? "default" : "secondary"}
          className="min-h-12 min-w-0 flex-col gap-1 rounded-xl px-1 py-1.5 text-xs leading-tight md:flex-row md:gap-2 md:px-4 md:text-sm"
          onClick={() => setAction(next)}>
          <Icon size={17} className="shrink-0" aria-hidden="true" /> {label}
        </Button>
      )}
    </div>

    <div role="tablist" aria-label={isProperty ? "Ficha de la propiedad" : "Ficha del cliente"}
      className="grid min-w-0 grid-cols-2 gap-1 rounded-2xl border border-white/10 bg-white/5 p-1 sm:grid-cols-4">
      {tabs.map(({ id: key, label }, index) => <button type="button" role="tab" key={key} id={`${uid}-${key}`}
        aria-selected={tab === key} aria-controls={`${uid}-panel-${key}`} tabIndex={tab === key ? 0 : -1}
        className={`flex min-h-11 min-w-0 flex-wrap items-center justify-center gap-x-1.5 rounded-xl px-2 py-1 text-sm font-medium ${
          tab === key ? "bg-white text-slate-950" : "text-stone-300 hover:bg-white/10"
        }`} onClick={() => setTab(key)} onKeyDown={event => navigateTabs(event, index)}>
        {isProperty && key === "interests" ? "Interesados" : label} {counts[key] !== undefined && <span className="rounded-full bg-stone-500/20 px-1.5 text-xs tabular-nums">{counts[key]}</span>}
      </button>)}
    </div>

    {tabs.map(({ id: key }) => <section key={key} role="tabpanel" id={`${uid}-panel-${key}`}
      aria-labelledby={`${uid}-${key}`} hidden={tab !== key} tabIndex={0}>
      {tab === key && key === "interests" && <div className="grid gap-3">
        <Button type="button" variant="secondary" className="min-h-11 justify-self-start gap-2" onClick={() => setAction("interest")}>
          <Plus size={16} aria-hidden="true" /> Agregar interés
        </Button>
        <PagedList data={interests} empty={isProperty ? "Todavía no hay interesados." : "Todavía no hay intereses."} renderItems={items => items.map(item => <InterestCard key={item.id} interest={item} {...visibility} onChanged={reloadCrm} />)} />
      </div>}
      {tab === key && key === "visits" && <div className="grid gap-4">
        <section className="grid gap-2">
          <h2 className="text-lg font-semibold">Próximas</h2>
          <PagedList data={upcoming} empty="No hay visitas próximas." renderItems={items => items.map(item => <VisitCard key={item.id} visit={item} {...visibility} onChanged={reloadCrm} />)} />
        </section>
        <section className="grid gap-2">
          <h2 className="text-lg font-semibold">Pasadas</h2>
          <PagedList data={past} empty="Todavía no hay visitas pasadas." renderItems={items => items.map(item => <VisitCard key={item.id} visit={item} {...visibility} onChanged={reloadCrm} />)} />
        </section>
      </div>}
      {tab === key && key === "proposals" && <PagedList data={proposals} empty="Todavía no hay propuestas." renderItems={items => items.map(item => <ProposalCard key={item.id} proposal={item} {...visibility} onChanged={reloadCrm} />)} />}
      {tab === key && key === "history" && <div className="grid gap-3">
        {history.error && <LoadError message={history.error} onRetry={history.loadMore} />}
        {(history.result || !history.error) && <ActivityTimeline activities={history.result?.items ?? []}
          loading={history.loading} hasMore={history.hasMore} onLoadMore={history.loadMore} onChanged={reloadCrm} />}
      </div>}
    </section>)}

    {action === "interest" && <InterestFormDialog {...fixed} onClose={close} onChanged={reloadCrm} />}
    {action === "visit" && <VisitFormDialog {...fixed} onClose={close} onChanged={reloadCrm} />}
    {action === "proposal" && <ProposalFormDialog {...fixed} onClose={close} onChanged={reloadCrm} />}
    {action === "note" && <ActivityComposer {...fixed} onClose={close} onChanged={() => {
      setTab("history");
      reloadCrm();
    }} />}
  </div>;
}
