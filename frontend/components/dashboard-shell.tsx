import Link from "next/link";
import { CalendarDays, Search } from "lucide-react";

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
      <section className="grid gap-6 xl:grid-cols-[1fr_380px]">
        <label className="relative z-10 flex h-14 w-full items-center gap-3 self-start rounded-full border border-white/50 bg-white px-6 text-slate-950 shadow-[0_24px_70px_rgba(0,0,0,0.35)]">
          <Search size={19} className="text-slate-500" />
          <input
            type="search"
            placeholder="Buscar clientes, propiedades o solicitudes"
            className="w-full bg-transparent text-sm font-medium text-slate-950 outline-none placeholder:text-slate-500"
          />
        </label>

        <article className="rounded-[28px] border border-white/10 bg-[#131920] p-6 shadow-soft">
          <div className="flex items-center justify-between">
            <div>
              <p className="text-xs uppercase tracking-[0.28em] text-stone-400">Agenda</p>
              <h2 className="mt-2 text-xl font-semibold">Seguimiento de hoy</h2>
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
            ["Propiedades", summary.properties, "/dashboard/propiedades"],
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
    </>
  );
}
