/** Conexión del usuario actual con su propio Google Calendar (GET /api/google-calendar). */
export type GoogleCalendarStatus = {
  /** false: el servidor no tiene credenciales de Google; la agenda funciona sin sincronizar. */
  enabled: boolean;
  connected: boolean;
  /** "revocado": Google rechazó el acceso (se quitó el permiso o venció); hay que volver a conectar. */
  status: "conectado" | "revocado" | null;
  google_email: string | null;
  /** Avisos de Google (notificación) en minutos antes de cada visita. Máximo 5, hasta 40320 (4 semanas). */
  reminder_minutes: number[];
  last_error: string | null;
  connected_at: string | null;
};

/** Respuesta de conectar, cambiar avisos o sincronizar: el estado más cuántas visitas se copiaron. */
export type GoogleSyncResult = GoogleCalendarStatus & {
  synced: number;
  failed: number;
};

/** Opciones sugeridas para los avisos. */
export const REMINDER_OPTIONS: { minutes: number; label: string }[] = [
  { minutes: 10, label: "10 minutos antes" },
  { minutes: 30, label: "30 minutos antes" },
  { minutes: 60, label: "1 hora antes" },
  { minutes: 120, label: "2 horas antes" },
  { minutes: 1440, label: "1 día antes" }
];

export function reminderLabel(minutes: number) {
  const known = REMINDER_OPTIONS.find(option => option.minutes === minutes);
  if (known) return known.label;
  if (minutes % 1440 === 0) return `${minutes / 1440} días antes`;
  if (minutes % 60 === 0) return `${minutes / 60} horas antes`;
  return `${minutes} minutos antes`;
}

/** Resultado de traer los cambios hechos en Google Calendar (POST /api/google-calendar/pull). */
export type GooglePullResult = {
  /** Visitas que se movieron en Google y se actualizaron en el CRM. 0 si no hubo cambios o no hay conexión. */
  updated: number;
};
