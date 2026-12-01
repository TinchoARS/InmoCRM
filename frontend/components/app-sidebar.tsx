"use client";

import { useRef, useState } from "react";
import { Building2, CalendarDays, Globe, History, LayoutGrid, LogOut, Menu, ShieldCheck, Sparkles, UsersRound, X } from "lucide-react";
import { signOut } from "next-auth/react";
import Link from "next/link";
import { usePathname } from "next/navigation";
import { useCurrentUser } from "@/components/current-user";
import { cn } from "@/lib/utils";
import { userRoleLabels } from "@/types/user";

const NAV_ITEMS = [
  { label: "Inicio", href: "/dashboard", icon: LayoutGrid },
  { label: "Propiedades", href: "/dashboard/propiedades", icon: Building2 },
  { label: "Clientes", href: "/dashboard/clientes", icon: UsersRound },
  { label: "Agenda", href: "/dashboard/agenda", icon: CalendarDays },
  { label: "Asistente", href: "/dashboard/asistente", icon: Sparkles }
] as const;

export function AppSidebar() {
  const pathname = usePathname();
  const { isAdmin, name, role } = useCurrentUser();
  const [open, setOpen] = useState(false);
  const [signingOut, setSigningOut] = useState(false);
  const [signOutError, setSignOutError] = useState(false);
  const menuButton = useRef<HTMLButtonElement>(null);
  const navItems = isAdmin ? [
    ...NAV_ITEMS,
    { label: "Usuarios", href: "/dashboard/usuarios", icon: ShieldCheck },
    { label: "Portales", href: "/dashboard/portales", icon: Globe },
    { label: "Actividad", href: "/dashboard/actividad", icon: History }
  ] : NAV_ITEMS;
  const initials = name.trim().split(/\s+/).slice(0, 2).map(word => word[0]).join("").toUpperCase();

  async function handleSignOut() {
    setSignOutError(false);
    setSigningOut(true);
    try {
      await signOut({ redirect: false });
      window.location.assign("/login");
    } catch {
      setSignOutError(true);
      setSigningOut(false);
    }
  }

  return (
    <aside
      className="relative z-20 self-start bg-forest-deep text-white lg:sticky lg:top-0 lg:flex lg:h-dvh lg:flex-col lg:overflow-y-auto lg:px-4 lg:py-8"
      onKeyDown={(event) => {
        if (event.key === "Escape" && open) {
          setOpen(false);
          menuButton.current?.focus();
        }
      }}
    >
      <div className="flex min-h-16 items-center justify-between gap-3 px-4 lg:mb-8 lg:min-h-0 lg:px-2">
        <Link href="/dashboard" className="inline-flex min-h-11 items-center rounded-lg focus-visible:outline-white" onClick={() => setOpen(false)}>
          <img src="/assets/logo-zorba-white.png" alt="Zorba Bienes Raíces" className="h-auto w-[114px] lg:w-[152px]" />
        </Link>
        <button
          ref={menuButton}
          type="button"
          className="inline-flex min-h-11 items-center gap-2 rounded-xl border border-white/25 px-3 text-sm font-semibold hover:bg-white/10 focus-visible:outline-white lg:hidden"
          aria-expanded={open}
          aria-controls="dashboard-navigation"
          onClick={() => setOpen(!open)}
        >
          {open ? <X size={20} aria-hidden="true" /> : <Menu size={20} aria-hidden="true" />}
          Menú
        </button>
      </div>
      <nav
        id="dashboard-navigation"
        aria-label="Menú principal"
        className={cn(
          "absolute inset-x-0 top-full max-h-[calc(100dvh-4rem)] flex-col gap-1.5 overflow-y-auto border-t border-white/15 bg-forest-deep p-4 text-sm shadow-lg lg:static lg:flex lg:max-h-none lg:flex-1 lg:overflow-visible lg:border-0 lg:p-0 lg:shadow-none",
          open ? "flex" : "hidden"
        )}
      >
        {navItems.map((item) => {
          const Icon = item.icon;
          const isActive = pathname === item.href ||
            (item.href !== "/dashboard" && pathname.startsWith(`${item.href}/`));

          return (
            <Link
              key={item.label}
              href={item.href}
              aria-current={isActive ? "page" : undefined}
              onClick={() => setOpen(false)}
              className={cn(
                "flex min-h-11 items-center gap-3 rounded-xl border border-transparent px-3 py-2.5 font-medium text-forest-soft transition-colors hover:bg-white/10 focus-visible:outline-white",
                isActive && "border-[#dfad95]/25 bg-[#dfad95]/15 font-semibold text-[#ffe0cd]"
              )}
            >
              <Icon size={19} strokeWidth={1.8} aria-hidden="true" />
              {item.label}
            </Link>
          );
        })}
        <div className="mt-3 space-y-2 border-t border-white/15 pt-3 lg:mt-auto">
          <div className="flex min-w-0 items-center gap-3 px-2 py-1">
            <span aria-hidden="true" className="grid size-10 shrink-0 place-items-center rounded-full bg-[#dfad95] font-semibold text-forest-deep">{initials}</span>
            <div className="min-w-0">
              <p className="break-words font-semibold">{name}</p>
              <p className="text-xs text-forest-soft">{userRoleLabels[role]}</p>
            </div>
          </div>
          <button
            type="button"
            className="flex min-h-11 w-full items-center gap-3 rounded-xl px-3 text-forest-soft hover:bg-white/10 focus-visible:outline-white disabled:opacity-60"
            disabled={signingOut}
            onClick={handleSignOut}
          >
            <LogOut size={18} aria-hidden="true" />
            {signingOut ? "Cerrando sesión…" : "Cerrar sesión"}
          </button>
          {signOutError && <p role="alert" className="px-3 text-red-200">No se pudo cerrar la sesión. Probá de nuevo.</p>}
        </div>
      </nav>
    </aside>
  );
}
