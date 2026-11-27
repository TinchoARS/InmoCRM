import { redirect } from "next/navigation";
import { backendFetch } from "@/lib/server/backend";

export type DashboardSnapshot = {
  summary: {
    clients: number;
    properties: number;
    /** Propiedades cargadas por el usuario de la sesión. */
    my_properties: number;
    requests: number;
    agenda: number;
  };
  /** Agenda personal del usuario de la sesión. Vacía hasta la semana 5 (Google Calendar). */
  agenda: Array<{
    title: string;
    time: string;
    client: string;
    property: string;
    status: string;
  }>;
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
