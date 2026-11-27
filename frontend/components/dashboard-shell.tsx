import Link from "next/link";
import { CalendarDays, Search } from "lucide-react";
import type { DashboardSnapshot } from "@/lib/api";

export function DashboardShell({ snapshot }: { snapshot: DashboardSnapshot | null }) {
  const summary = snapshot?.summary ?? {
    clients: 0,
    properties: 0,
    my_properties: 0,
    requests: 0,
    agenda: 0
  };

  const agenda = snapshot?.agenda ?? [];

  return (
    <div className="grid min-w-0 gap-4 xl:grid-cols-[minmax(0,1fr)_minmax(0,380px)] xl:grid-rows-[auto_1fr]">
      <label className="flex min-h-14 min-w-0 items-center gap-3 self-start rounded-full border border-white/50 bg-white px-4 text-slate-950 shadow-[0_24px_70px_rgba(0,0,0,0.35)] focus-within:ring-2 focus-within:ring-white/60 sm:px-6">
        <Search size={19} aria-hidden="true" className="shrink-0 text-slate-500" />
        <span className="sr-only">Buscar clientes, propiedades o solicitudes</span>
        <input
          type="search"
          placeholder="Buscar en el CRM"
          className="min-h-11 min-w-0 flex-1 bg-transparent text-base font-medium text-slate-950 outline-none placeholder:text-slate-500"
        />
      </label>

      <section aria-label="Resumen" className="grid min-w-0 grid-cols-2 gap-3 self-start sm:grid-cols-3 sm:gap-4">
        {([
          ["Clientes", summary.clients, "/dashboard/clientes"],
          ["Propiedades", summary.properties, "/dashboard/propiedades"],
          ["Mis propiedades", summary.my_properties, "/dashboard/propiedades?mias=1"],
          ["Solicitudes", summary.requests, null],
          ["Agenda", summary.agenda, null]
        ] as const).map(([label, value, href]) => (
          <article key={label} className="min-w-0 rounded-3xl border border-white/10 bg-white/5 px-3 pb-4 pt-2 sm:px-5">
            <div className="flex min-h-11 items-center justify-between gap-1">
              <h2 className="min-w-0 text-sm text-stone-400 [overflow-wrap:anywhere]">{label}</h2>
              {href && (
                <Link href={href} aria-label={`Ir a ${label.toLowerCase()}`}
                  className="inline-flex size-11 shrink-0 items-center justify-center rounded-xl bg-white/5 text-sm font-medium text-stone-200 transition hover:bg-white/10 focus-visible:outline focus-visible:outline-2 focus-visible:outline-white">
                  Ir
                </Link>
              )}
            </div>
            <p className="text-2xl font-semibold tabular-nums [overflow-wrap:anywhere] sm:text-3xl">{value}</p>
          </article>
        ))}
      </section>

      <article className="min-w-0 self-start rounded-[28px] border border-white/10 bg-[#131920] p-4 shadow-soft sm:p-6 xl:col-start-2 xl:row-span-2 xl:row-start-1">
        <div className="flex items-center justify-between gap-3">
          <h2 className="text-xl font-semibold">Tu agenda</h2>
          <CalendarDays aria-hidden="true" className="shrink-0 text-stone-400" />
        </div>

        <div className="mt-6 space-y-3">
          {agenda.length === 0 ? (
            <div className="space-y-1 text-sm">
              <p>No tenés visitas agendadas.</p>
              <p className="text-stone-400">Se va a sincronizar con tu Google Calendar.</p>
            </div>
          ) : agenda.map((item) => (
            <div key={`${item.title}-${item.time}`} className="rounded-2xl border border-white/10 bg-white/5 p-4">
              <div className="flex flex-wrap items-start justify-between gap-2">
                <div className="min-w-0 [overflow-wrap:anywhere]">
                  <p className="font-medium">{item.title}</p>
                  <p className="mt-1 text-sm text-stone-400">
                    {item.client} - {item.property}
                  </p>
                </div>
                <span className="rounded-full bg-white/10 px-3 py-1 text-xs text-stone-300">
                  {item.time}
                </span>
              </div>
              <p className="mt-3 break-words text-sm text-stone-400">{item.status}</p>
            </div>
          ))}
        </div>
      </article>
    </div>
  );
}
