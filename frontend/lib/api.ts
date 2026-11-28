import type { Visit } from "@/types/crm";
import { redirect } from "next/navigation";
import { backendFetch } from "@/lib/server/backend";

export type DashboardSnapshot = {
  summary: {
    clients: number;
    properties: number;
    /** Propiedades cargadas por el usuario de la sesión. */
    my_properties: number;
    /** Propuestas pendientes o en contraoferta, de todo el equipo. */
    pending_proposals: number;
    /** Visitas programadas del usuario desde hoy. */
    agenda: number;
  };
  /** Próximas visitas programadas del usuario de la sesión (hasta 5), desde hoy. */
  agenda: Visit[];
};

/**
 * Se usa desde server components: llama al backend directo con el token de la sesión.
 * Devuelve null si el backend falla (la pantalla muestra el estado vacío) y manda al login
 * si la sesión venció o el usuario fue desactivado.
 */
export async function getDashboardSnapshot(): Promise<DashboardSnapshot | null> {
  let response: Response;
  try {
    response = await backendFetch("/api/dashboard");
  } catch {
    return null;
  }

  if (response.status === 401) {
    redirect("/login?expired=1&callbackUrl=%2Fdashboard");
  }

  return response.ok ? response.json() : null;
}
