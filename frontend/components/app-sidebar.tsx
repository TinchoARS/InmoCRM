"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";
import { cn } from "@/lib/utils";

const NAV_ITEMS = [
  { label: "Dashboard", href: "/dashboard" },
  { label: "Clientes", href: "/dashboard/clientes" },
  { label: "Propiedades", href: "/dashboard/propiedades" },
  { label: "Solicitudes", href: "/dashboard", disabled: true },
  { label: "Agenda", href: "/dashboard", disabled: true }
] as const;

export function AppSidebar() {
  const pathname = usePathname();

  return (
    <aside className="border-r border-white/10 bg-black/25 px-5 py-6 backdrop-blur max-lg:border-b max-lg:border-r-0">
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
    </aside>
  );
}
