import Link from "next/link";
import { ArrowRight, CalendarDays, Sparkles } from "lucide-react";

type Snapshot = {
  summary: {
    clients: number;
    properties: number;
    requests: number;
    agenda: number;
  };
  agenda: Array<{
    title: string;
    time: string;
    client: string;
    property: string;
    status: string;
  }>;
};

export function DashboardShell({ snapshot }: { snapshot: Snapshot | null }) {
  const summary = snapshot?.summary ?? {
    clients: 0,
    properties: 0,
    requests: 0,
    agenda: 0
  };

  const agenda = snapshot?.agenda ?? [
    {
      title: "Reunion de seguimiento",
      time: "09:30",
      client: "Sin datos",
      property: "Pendiente",
      status: "Hoy"
    }
  ];

  return (
    <>
      <section className="grid gap-6 xl:grid-cols-[1.2fr_0.8fr]">
        <article className="rounded-[28px] border border-white/10 bg-white/5 p-8 shadow-soft backdrop-blur">
          <p className="text-xs uppercase tracking-[0.28em] text-stone-400">Estado general</p>
          <h1 className="mt-3 max-w-3xl text-4xl font-semibold leading-tight lg:text-5xl">
            Un solo lugar para clientes, propiedades y el control operativo de la inmobiliaria.
          </h1>
          <p className="mt-4 max-w-2xl text-base leading-7 text-stone-300">
            La semana 2 suma el módulo de clientes con CRUD, búsqueda y filtros. El panel ya refleja
            el conteo real desde la base de datos.
          </p>

          <div className="mt-6 flex flex-wrap gap-3">
            <Link
              href="/dashboard/clientes"
              className="inline-flex items-center gap-2 rounded-full bg-white px-5 py-3 text-sm font-medium text-slate-950 transition hover:opacity-90"
            >
              Gestionar clientes <ArrowRight size={16} />
            </Link>
          </div>
        </article>

        <article className="rounded-[28px] border border-white/10 bg-[#131920] p-8 shadow-soft">
          <div className="flex items-center justify-between">
            <div>
              <p className="text-xs uppercase tracking-[0.28em] text-stone-400">Agenda</p>
              <h2 className="mt-2 text-2xl font-semibold">Seguimiento de hoy</h2>
            </div>
            <CalendarDays className="text-stone-400" />
          </div>

          <div className="mt-6 space-y-3">
            {agenda.map((item) => (
              <div key={`${item.title}-${item.time}`} className="rounded-2xl border border-white/10 bg-white/5 p-4">
                <div className="flex items-center justify-between gap-4">
                  <div>
                    <p className="font-medium">{item.title}</p>
                    <p className="mt-1 text-sm text-stone-400">
                      {item.client} - {item.property}
                    </p>
                  </div>
                  <span className="rounded-full bg-white/10 px-3 py-1 text-xs text-stone-300">
                    {item.time}
                  </span>
                </div>
                <p className="mt-3 text-sm text-stone-400">{item.status}</p>
              </div>
            ))}
          </div>
        </article>
      </section>

      <section className="grid gap-4 md:grid-cols-2 xl:grid-cols-4">
        {(
          [
            ["Clientes", summary.clients, "/dashboard/clientes"],
            ["Propiedades", summary.properties, null],
            ["Solicitudes", summary.requests, null],
            ["Agenda", summary.agenda, null]
          ] as const
        ).map(([label, value, href]) => (
          <article key={String(label)} className="rounded-3xl border border-white/10 bg-white/5 p-6">
            <p className="text-sm text-stone-400">{label}</p>
            <p className="mt-3 text-4xl font-semibold">{value}</p>
            {href ? (
              <Link href={href} className="mt-2 inline-block text-sm text-stone-300 transition hover:text-white">
                Ver módulo
              </Link>
            ) : (
              <p className="mt-2 text-sm text-stone-400">Próximas semanas</p>
            )}
          </article>
        ))}
      </section>

      <section className="rounded-[28px] border border-white/10 bg-white/5 p-6 shadow-soft">
        <div className="flex items-center justify-between gap-4">
          <div>
            <p className="text-xs uppercase tracking-[0.28em] text-stone-400">Avance</p>
            <h2 className="mt-2 text-2xl font-semibold">Semana 2 en curso</h2>
          </div>
          <Sparkles className="text-stone-400" />
        </div>

        <div className="mt-6 grid gap-3 md:grid-cols-3">
          {[
            "CRUD completo de clientes en FastAPI",
            "Búsqueda y filtros en el panel de clientes",
            "Conteo real de clientes en el dashboard"
          ].map((item) => (
            <div key={item} className="rounded-2xl border border-white/10 bg-black/20 p-4 text-sm text-stone-300">
              {item}
            </div>
          ))}
        </div>
      </section>
    </>
  );
}
