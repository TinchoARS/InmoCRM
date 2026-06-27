"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";
import { cn } from "@/lib/utils";

const NAV_ITEMS = [
  { label: "Dashboard", href: "/dashboard" },
  { label: "Clientes", href: "/dashboard/clientes" },
  { label: "Propiedades", href: "/dashboard", disabled: true },
  { label: "Solicitudes", href: "/dashboard", disabled: true },
  { label: "Agenda", href: "/dashboard", disabled: true }
] as const;

export function AppSidebar({ sessionName }: { sessionName: string }) {
  const pathname = usePathname();

  return (
    <aside className="border-r border-white/10 bg-black/25 px-5 py-6 backdrop-blur">
      <img src="/assets/logo-zorba-white.png" alt="Zorba Bienes Raices" className="mb-8 w-56" />

      <nav className="grid gap-2 text-sm text-stone-300">
        {NAV_ITEMS.map((item) => {
          const isActive = pathname === item.href && !("disabled" in item && item.disabled);

          if ("disabled" in item && item.disabled) {
            return (
              <span
                key={item.label}
                className="cursor-not-allowed rounded-2xl border border-transparent px-4 py-3 text-stone-500"
              >
                {item.label}
              </span>
            );
          }

          return (
            <Link
              key={item.label}
              href={item.href}
              className={cn(
                "rounded-2xl border border-transparent px-4 py-3 transition hover:border-white/10 hover:bg-white/5",
                isActive && "border-white/10 bg-white/5 text-white"
              )}
            >
              {item.label}
            </Link>
          );
        })}
      </nav>

      <div className="mt-8 rounded-3xl border border-white/10 bg-white/5 p-5">
        <p className="text-xs uppercase tracking-[0.28em] text-stone-400">Sesión</p>
        <p className="mt-2 text-lg font-medium">{sessionName}</p>
        <p className="mt-1 text-sm text-stone-400">Acceso administrativo activo</p>
      </div>
    </aside>
  );
}
