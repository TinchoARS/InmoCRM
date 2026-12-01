import Link from "next/link";
import { ArrowRight, ArrowUpRight, Building2, CalendarDays, ClipboardList, KeyRound, Search, UsersRound } from "lucide-react";
import { formatDay, formatTime } from "@/components/crm/format";
import { PortalLeadsCard } from "@/components/portals/portal-leads-card";
import { Card } from "@/components/ui/card";
import type { DashboardSnapshot } from "@/lib/api";
import { cn } from "@/lib/utils";

const metrics = [
  { key: "properties", label: "Propiedades", href: "/dashboard/propiedades", icon: Building2, color: "bg-brand-soft text-brand-strong" },
  { key: "my_properties", label: "Mis propiedades", href: "/dashboard/propiedades?mias=1", icon: KeyRound, color: "bg-forest-soft text-forest" },
  { key: "clients", label: "Mis clientes", href: "/dashboard/clientes", icon: UsersRound, color: "bg-ocean-soft text-ocean" },
  { key: "pending_proposals", label: "Propuestas pendientes", href: null, icon: ClipboardList, color: "bg-berry-soft text-berry" },
  { key: "agenda", label: "Visitas programadas", href: "/dashboard/agenda", icon: CalendarDays, color: "bg-honey-soft text-honey" }
] as const;

const shortcutClass = "inline-flex min-h-11 items-center justify-center gap-2 rounded-xl px-2.5 text-sm font-semibold transition-colors focus-visible:outline-white sm:px-3.5";

export function DashboardShell({ snapshot }: { snapshot: DashboardSnapshot | null }) {
  const agenda = snapshot?.agenda ?? [];

  return (
    <div className="grid min-w-0 gap-6 sm:gap-8">
      <section aria-labelledby="dashboard-title" className="grid overflow-hidden rounded-[1.5rem] bg-forest-deep text-white shadow-lifted md:grid-cols-[minmax(0,1fr)_minmax(0,1fr)]">
        <div className="flex flex-col justify-center p-5 sm:p-8 lg:p-9 xl:p-11">
          <h1 id="dashboard-title" className="font-display text-4xl leading-[1.04] tracking-tight text-[#fff5e8] sm:text-[2.75rem] xl:text-[3.65rem]">
            Panel inmobiliario
          </h1>
          <div className="mt-5 flex flex-wrap gap-2 sm:mt-7">
            <Link href="/dashboard/propiedades" className={cn(shortcutClass, "bg-[#f5d9c6] text-forest-deep hover:bg-[#ffe9d8]")}>
              <Search size={16} aria-hidden="true" /> Buscar propiedades
            </Link>
            <Link href="/dashboard/clientes" className={cn(shortcutClass, "border border-white/25 hover:bg-white/10")}>
              Ver clientes <ArrowRight size={16} aria-hidden="true" />
            </Link>
          </div>
        </div>
        <div aria-hidden="true" className="relative h-36 md:h-full md:min-h-72">
          <img src="/assets/arquitectura-salta.webp" alt="" className="absolute inset-0 size-full object-cover object-[center_56%]" />
        </div>
      </section>

      <div className="grid min-w-0 items-start gap-6 xl:grid-cols-[minmax(0,1.65fr)_minmax(0,1fr)] xl:gap-7">
        <section aria-labelledby="summary-title" className="min-w-0">
          <h2 id="summary-title" className="mb-3 font-display text-[1.75rem] leading-tight tracking-tight sm:mb-4 sm:text-3xl">Resumen de actividad</h2>
          <div className="grid min-w-0 grid-cols-2 gap-3 sm:grid-cols-3 sm:gap-4">
            {metrics.map(({ key, label, href, icon: Icon, color }) => {
              const content = (
                <>
                  <div className="flex items-center justify-between gap-1">
                    <span className={cn("grid size-10 shrink-0 place-items-center rounded-xl", color)}>
                      <Icon size={20} strokeWidth={1.8} aria-hidden="true" />
                    </span>
                    {href && <ArrowUpRight size={17} aria-hidden="true" className="shrink-0 text-subtle group-hover:text-brand" />}
                  </div>
                  <p className="mt-3 font-display text-3xl leading-none tabular-nums [overflow-wrap:anywhere] sm:text-4xl">
                    {snapshot?.summary[key].toLocaleString("es-AR") ?? "—"}
                  </p>
                  <p className="mt-1.5 text-sm font-medium leading-snug text-secondary [overflow-wrap:anywhere]">{label}</p>
                </>
              );
              const cardClass = "min-w-0 rounded-2xl border border-line bg-surface p-3.5 shadow-soft sm:p-4";
              return href ? (
                <Link key={key} href={href} className={cn(cardClass, "group transition hover:border-brand/40 hover:shadow-lifted")}>{content}</Link>
              ) : (
                <div key={key} className={cardClass}>{content}</div>
              );
            })}
          </div>
          {!snapshot && <p role="status" className="mt-3 text-sm text-subtle">No se pudo cargar el resumen.</p>}
          <div className="mt-6 empty:hidden"><PortalLeadsCard /></div>
        </section>

        <section aria-labelledby="agenda-title" className="min-w-0">
          <h2 id="agenda-title" className="mb-3 font-display text-[1.75rem] leading-tight tracking-tight sm:mb-4 sm:text-3xl">Próximas visitas</h2>
          <Card className="min-w-0 overflow-hidden">
            {agenda.length === 0 ? (
              <p className="flex items-center gap-3 p-4 text-sm text-secondary sm:p-5">
                <span className="grid size-10 shrink-0 place-items-center rounded-xl bg-forest-soft text-forest"><CalendarDays size={20} aria-hidden="true" /></span>
                {snapshot ? "No tenés visitas agendadas." : "No se pudieron cargar tus visitas."}
              </p>
            ) : (
              <ul className="divide-y divide-line p-2">
                {agenda.map(visit => (
                  <li key={visit.id} className="min-w-0">
                    <Link href={`/dashboard/clientes/${visit.client.id}`} className="flex min-h-11 min-w-0 items-center gap-3 rounded-xl p-2.5 transition-colors hover:bg-hover">
                      <time dateTime={visit.scheduled_at} className="grid min-w-[4.4rem] shrink-0 gap-0.5 rounded-lg bg-forest-soft px-2 py-1.5 text-center text-xs font-semibold leading-tight text-forest">
                        {formatDay(visit.scheduled_at)}
                        <span className="font-normal tabular-nums">{formatTime(visit.scheduled_at)}</span>
                      </time>
                      <span className="grid min-w-0 gap-0.5 text-sm [overflow-wrap:anywhere]">
                        <span className="font-semibold">{visit.client.name}</span>
                        <span className="text-secondary">{visit.property.address}</span>
                      </span>
                    </Link>
                  </li>
                ))}
              </ul>
            )}
            <Link href="/dashboard/agenda" className="flex min-h-12 items-center justify-between gap-2 border-t border-line px-4 text-sm font-semibold text-brand-strong transition-colors hover:bg-brand-soft sm:px-5">
              Ver agenda <ArrowRight size={17} aria-hidden="true" />
            </Link>
          </Card>
        </section>
      </div>
    </div>
  );
}
