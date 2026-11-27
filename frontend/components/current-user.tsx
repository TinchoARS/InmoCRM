"use client";

import { createContext, useContext } from "react";

import type { UserRole } from "@/types/user";

export type CurrentUser = {
  id: string;
  name: string;
  email: string;
  role: UserRole;
};

const CurrentUserContext = createContext<CurrentUser | null>(null);

/** Lo monta `app/dashboard/layout.tsx` con los datos de la sesión (lado servidor). */
export function CurrentUserProvider({ user, children }: { user: CurrentUser; children: React.ReactNode }) {
  return <CurrentUserContext.Provider value={user}>{children}</CurrentUserContext.Provider>;
}

/** Usuario logueado dentro de /dashboard. Usar `isAdmin` para mostrar u ocultar acciones. */
export function useCurrentUser() {
  const user = useContext(CurrentUserContext);
  if (!user) {
    throw new Error("useCurrentUser debe usarse dentro de CurrentUserProvider");
  }
  return { ...user, isAdmin: user.role === "admin" };
}
