"use client";

import { useRef, useState } from "react";
import { LogOut, Menu, UserCircle, X } from "lucide-react";
import { signOut } from "next-auth/react";
import Link from "next/link";
import { usePathname } from "next/navigation";
import { useCurrentUser } from "@/components/current-user";
import { Button } from "@/components/ui/button";
import { cn } from "@/lib/utils";
import { userRoleLabels } from "@/types/user";

const NAV_ITEMS = [
  { label: "Dashboard", href: "/dashboard" },
  { label: "Clientes", href: "/dashboard/clientes" },
  { label: "Propiedades", href: "/dashboard/propiedades" },
  { label: "Solicitudes", href: "/dashboard", disabled: true },
  { label: "Agenda", href: "/dashboard", disabled: true }
] as const;

export function AppSidebar() {
  const pathname = usePathname();
  const { isAdmin, name, role } = useCurrentUser();
  const [open, setOpen] = useState(false);
  const [signingOut, setSigningOut] = useState(false);
  const [signOutError, setSignOutError] = useState(false);
  const menuButton = useRef<HTMLButtonElement>(null);
  const navItems = isAdmin ? [...NAV_ITEMS, { label: "Usuarios", href: "/dashboard/usuarios" }] : NAV_ITEMS;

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
      className="relative z-20 border-b border-white/10 bg-black/25 px-4 backdrop-blur md:py-2 lg:border-b-0 lg:border-r lg:px-5 lg:py-6"
      onKeyDown={(event) => {
        if (event.key === "Escape" && open) {
          setOpen(false);
          menuButton.current?.focus();
        }
      }}
    >
      <div className="grid h-14 grid-cols-[1fr_auto_1fr] items-center md:block md:h-auto lg:hidden">
        <Button
          ref={menuButton}
          type="button"
          variant="ghost"
          className="min-h-11 justify-self-start gap-2 px-2 md:px-3"
          aria-expanded={open}
          aria-controls="dashboard-navigation"
          onClick={() => setOpen(!open)}
        >
          {open ? <X size={20} aria-hidden="true" /> : <Menu size={20} aria-hidden="true" />}
          Menú
        </Button>
        <img src="/assets/logo-zorba-white.png" alt="Zorba Bienes Raíces" className="h-8 w-24 object-contain md:hidden" />
        <UserCircle size={24} aria-hidden="true" className="justify-self-end text-stone-300 md:hidden" />
      </div>
      <nav
        id="dashboard-navigation"
        aria-label="Menú principal"
        className={cn(
          "absolute inset-x-0 top-full max-h-[calc(100dvh-4rem)] gap-1 overflow-y-auto border-b border-white/10 bg-[#10151b] p-4 text-sm text-stone-300 shadow-lg lg:static lg:grid lg:max-h-none lg:gap-2 lg:overflow-visible lg:border-0 lg:bg-transparent lg:p-0 lg:shadow-none",
          open ? "grid" : "hidden"
        )}
      >
        <div className="mb-1 min-w-0 border-b border-white/10 px-4 pb-3 text-sm md:hidden">
          <p className="break-words font-medium text-white">{name}</p>
          <p>{userRoleLabels[role]}</p>
        </div>
        {navItems.map((item) => {
          const isActive = pathname === item.href ||
            (item.href !== "/dashboard" && pathname.startsWith(`${item.href}/`));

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
              aria-current={isActive ? "page" : undefined}
              onClick={() => setOpen(false)}
              className={cn(
                "flex min-h-11 items-center rounded-2xl border border-transparent px-4 py-3 transition hover:border-white/10 hover:bg-white/5",
                isActive && "border-white/10 bg-white/5 text-white"
              )}
            >
              {item.label}
            </Link>
          );
        })}
        <Button
          type="button"
          variant="ghost"
          className="mt-1 min-h-11 justify-start gap-2 border-t border-white/10 disabled:opacity-60"
          disabled={signingOut}
          onClick={handleSignOut}
        >
          <LogOut size={18} aria-hidden="true" />
          {signingOut ? "Cerrando sesión…" : "Cerrar sesión"}
        </Button>
        {signOutError && <p role="alert" className="px-4 text-red-300">No se pudo cerrar la sesión. Probá de nuevo.</p>}
      </nav>
    </aside>
  );
}
