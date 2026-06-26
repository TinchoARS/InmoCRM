import Link from "next/link";
import { ArrowRight, CalendarDays, ShieldCheck, Sparkles } from "lucide-react";
import { cn } from "@/lib/utils";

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

export function DashboardShell({
  sessionName,
  snapshot
}: {
  sessionName: string;
  snapshot: Snapshot | null;
}) {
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
    <div className="grid min-h-screen grid-cols-[280px_1fr] bg-transparent text-white max-lg:grid-cols-1">
      <aside className="border-r border-white/10 bg-black/25 px-5 py-6 backdrop-blur">
        <img
          src="/assets/logo-zorba-white.png"
          alt="Zorba Bienes Raices"
          className="mb-8 w-56"
        />

        <nav className="grid gap-2 text-sm text-stone-300">
          {["Dashboard", "Clientes", "Propiedades", "Solicitudes", "Agenda"].map((item, index) => (
            <Link
              key={item}
              href={index === 0 ? "/dashboard" : "/dashboard"}
              className={cn(
                "rounded-2xl border border-transparent px-4 py-3 transition hover:border-white/10 hover:bg-white/5",
                index === 0 && "border-white/10 bg-white/5 text-white"
              )}
            >
              {item}
            </Link>
          ))}
        </nav>

        <div className="mt-8 rounded-3xl border border-white/10 bg-white/5 p-5">
          <p className="text-xs uppercase tracking-[0.28em] text-stone-400">Sesión</p>
          <p className="mt-2 text-lg font-medium">{sessionName}</p>
          <p className="mt-1 text-sm text-stone-400">Acceso administrativo activo</p>
        </div>
      </aside>

      <main className="space-y-6 p-6 lg:p-8">
        <section className="grid gap-6 xl:grid-cols-[1.2fr_0.8fr]">
          <article className="rounded-[28px] border border-white/10 bg-white/5 p-8 shadow-soft backdrop-blur">
            <p className="text-xs uppercase tracking-[0.28em] text-stone-400">Estado general</p>
            <h1 className="mt-3 max-w-3xl text-4xl font-semibold leading-tight lg:text-5xl">
              Un solo lugar para clientes, propiedades y el control operativo de la inmobiliaria.
            </h1>
            <p className="mt-4 max-w-2xl text-base leading-7 text-stone-300">
              Esta primera semana deja resuelta la base: autenticación, panel principal, base de datos,
              contenedores y la estructura lista para crecer por módulos.
            </p>

            <div className="mt-6 flex flex-wrap gap-3">
              <Link
                href="/dashboard"
                className="inline-flex items-center gap-2 rounded-full bg-white px-5 py-3 text-sm font-medium text-slate-950 transition hover:opacity-90"
              >
                Ver panel <ArrowRight size={16} />
              </Link>
              <span className="inline-flex items-center gap-2 rounded-full border border-white/10 bg-black/20 px-5 py-3 text-sm text-stone-300">
                <ShieldCheck size={16} /> Auth.js
              </span>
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
          {[
            ["Clientes", summary.clients],
            ["Propiedades", summary.properties],
            ["Solicitudes", summary.requests],
            ["Agenda", summary.agenda]
          ].map(([label, value]) => (
            <article key={String(label)} className="rounded-3xl border border-white/10 bg-white/5 p-6">
              <p className="text-sm text-stone-400">{label}</p>
              <p className="mt-3 text-4xl font-semibold">{value}</p>
              <p className="mt-2 text-sm text-stone-400">Base inicial para la semana 2 a 6</p>
            </article>
          ))}
        </section>

        <section className="rounded-[28px] border border-white/10 bg-white/5 p-6 shadow-soft">
          <div className="flex items-center justify-between gap-4">
            <div>
              <p className="text-xs uppercase tracking-[0.28em] text-stone-400">Infraestructura</p>
              <h2 className="mt-2 text-2xl font-semibold">Semana 1 lista</h2>
            </div>
            <Sparkles className="text-stone-400" />
          </div>

          <div className="mt-6 grid gap-3 md:grid-cols-3">
            {[
              "Next.js + TypeScript con base visual oscura",
              "FastAPI + SQLAlchemy 2 + Alembic",
              "PostgreSQL + Docker Compose"
            ].map((item) => (
              <div key={item} className="rounded-2xl border border-white/10 bg-black/20 p-4 text-sm text-stone-300">
                {item}
              </div>
            ))}
          </div>
        </section>
      </main>
    </div>
  );
}
