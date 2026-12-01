import { apiRequest } from "@/lib/http";
import type { GoogleCalendarStatus, GooglePullResult, GoogleSyncResult } from "@/types/google-calendar";

export function fetchGoogleCalendarStatus() {
  return apiRequest<GoogleCalendarStatus>("/google-calendar", {}, "No se pudo consultar Google Calendar");
}

/** Devuelve la URL de Google: el navegador tiene que ir ahí (window.location.assign). 503 si no está configurado. */
export async function startGoogleConnection() {
  const body = await apiRequest<{ authorization_url: string }>(
    "/google-calendar/connect", { method: "POST" }, "No se pudo iniciar la conexión con Google"
  );
  return body.authorization_url;
}

/**
 * Termina la conexión con lo que Google dejó en la URL de retorno (?code&state).
 * Llamar UNA sola vez por código (el código de Google es de un solo uso).
 * 400: state vencido / de otro usuario / sin permiso de calendario. 502: Google falló.
 */
export function finishGoogleConnection(code: string, state: string) {
  return apiRequest<GoogleSyncResult>(
    "/google-calendar/callback", { method: "POST", json: { code, state } }, "No se pudo conectar Google Calendar"
  );
}

/** Cambia los avisos y los aplica a las próximas visitas. */
export function updateGoogleReminders(reminderMinutes: number[]) {
  return apiRequest<GoogleSyncResult>(
    "/google-calendar", { method: "PATCH", json: { reminder_minutes: reminderMinutes } }, "No se pudieron guardar los avisos"
  );
}

/** Vuelve a copiar las próximas visitas. 409 si no está conectado. */
export function syncGoogleCalendar() {
  return apiRequest<GoogleSyncResult>("/google-calendar/sync", { method: "POST" }, "No se pudo sincronizar");
}

/**
 * Trae al CRM las visitas que el usuario movió en su Google Calendar (día, hora o duración).
 * Sin conexión o sin cambios devuelve { updated: 0 }. Si updated > 0, recargar la agenda.
 */
export function pullGoogleChanges() {
  return apiRequest<GooglePullResult>("/google-calendar/pull", { method: "POST" }, "No se pudieron traer los cambios de Google");
}

/** Saca del calendario los eventos de visitas futuras y quita el permiso. */
export function disconnectGoogleCalendar() {
  return apiRequest<void>("/google-calendar", { method: "DELETE" }, "No se pudo desconectar Google Calendar");
}
