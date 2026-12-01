/**
 * Relación cliente-propiedad (semana 4): intereses, visitas, propuestas e historial.
 * Contrato de /api/interests, /api/visits, /api/proposals y /api/activities.
 */

import type { PropertyCurrency, PropertyOperationType, PropertyStatus } from "@/types/property";

export type UserRef = { id: number; name: string };
export type ClientRef = { id: number; name: string; phone: string };
export type PropertyRef = {
  id: number;
  address: string;
  operation_type: PropertyOperationType;
  status: PropertyStatus;
  price: number | null;
  currency: PropertyCurrency;
  /** Miniatura de la portada, o null si no tiene fotos. */
  cover_thumb: string | null;
};

export type Paginated<T> = { items: T[]; total: number; page: number; page_size: number };

// ---------------------------------------------------------------------------
// Intereses: como mucho uno por cliente y propiedad (si ya existe, POST responde 409).
// ---------------------------------------------------------------------------

export type InterestLevel = "alto" | "medio" | "bajo";
export const INTEREST_LEVEL_LABELS: Record<InterestLevel, string> = { alto: "Alto", medio: "Medio", bajo: "Bajo" };

export type Interest = {
  id: number;
  level: InterestLevel;
  notes: string | null;
  client: ClientRef;
  property: PropertyRef;
  created_by: UserRef | null;
  created_at: string;
  updated_at: string;
  /** Si el usuario de la sesión lo puede quitar (quien lo cargó, el dueño del cliente o un admin). Editar: cualquiera que vea el cliente. */
  can_delete: boolean;
};

export type InterestPayload = { client_id: number; property_id: number; level?: InterestLevel; notes?: string | null };
export type InterestUpdatePayload = { level?: InterestLevel; notes?: string | null };

// ---------------------------------------------------------------------------
// Visitas. `assigned_to` es el responsable: la visita está en SU agenda.
// ---------------------------------------------------------------------------

export type VisitStatus = "programada" | "realizada" | "cancelada" | "no_asistio";
export const VISIT_STATUS_LABELS: Record<VisitStatus, string> = {
  programada: "Programada",
  realizada: "Realizada",
  cancelada: "Cancelada",
  no_asistio: "No asistió"
};
/** Duración en minutos: entre 15 y 480. */
export const VISIT_DURATION_OPTIONS = [30, 45, 60, 90, 120] as const;

export type Visit = {
  id: number;
  /** ISO en UTC ("2026-12-01T18:00:00Z"). Mostrar en hora local. */
  scheduled_at: string;
  duration_minutes: number;
  status: VisitStatus;
  notes: string | null;
  /** Resultado de la visita, al cerrarla. */
  feedback: string | null;
  client: ClientRef;
  property: PropertyRef;
  assigned_to: UserRef | null;
  created_by: UserRef | null;
  created_at: string;
  updated_at: string;
  /** Ya está como evento en el Google Calendar del responsable. */
  google_synced: boolean;
  /** Por qué no se pudo copiar a Google (null si está bien o no aplica). */
  google_sync_error: string | null;
  /** Si el usuario de la sesión la puede editar: responsable, quien la agendó, dueño del cliente o admin. Si no, PATCH responde 403. */
  can_edit: boolean;
};

export type VisitPayload = {
  client_id: number;
  property_id: number;
  /** ISO con zona horaria: usar `new Date(...).toISOString()`. Sin zona, la API responde 422. */
  scheduled_at: string;
  duration_minutes?: number;
  /** Por defecto, el usuario de la sesión. */
  assigned_to_id?: number;
  notes?: string | null;
  /** Si el responsable ya tiene una visita a esa hora la API responde 409; con true se agenda igual. */
  allow_overlap?: boolean;
};

export type VisitUpdatePayload = Partial<{
  scheduled_at: string;
  duration_minutes: number;
  assigned_to_id: number;
  status: VisitStatus;
  notes: string | null;
  feedback: string | null;
  allow_overlap: boolean;
}>;

/** Cuerpo del 409 por choque de horarios (en `ApiError.body`). */
export type VisitConflict = { detail: string; conflicts: Visit[] };

export type VisitFilters = {
  client_id?: number;
  property_id?: number;
  /** Id del responsable: la agenda de un usuario. */
  assigned_to?: number;
  status?: VisitStatus;
  /** ISO con zona, incluido. */
  date_from?: string;
  /** ISO con zona, excluido. */
  date_to?: string;
  order?: "asc" | "desc";
  page?: number;
  page_size?: number;
};

// ---------------------------------------------------------------------------
// Propuestas. Aceptar una no cambia sola el estado de la propiedad.
// ---------------------------------------------------------------------------

export type ProposalStatus = "pendiente" | "contraoferta" | "aceptada" | "rechazada" | "retirada";
export const PROPOSAL_STATUS_LABELS: Record<ProposalStatus, string> = {
  pendiente: "Pendiente",
  contraoferta: "Contraoferta",
  aceptada: "Aceptada",
  rechazada: "Rechazada",
  retirada: "Retirada"
};

export type Proposal = {
  id: number;
  amount: number;
  currency: PropertyCurrency;
  status: ProposalStatus;
  notes: string | null;
  client: ClientRef;
  property: PropertyRef;
  created_by: UserRef | null;
  created_at: string;
  updated_at: string;
  /** Si el usuario de la sesión la puede editar: quien la cargó, el dueño del cliente o un admin. Si no, PATCH responde 403. */
  can_edit: boolean;
};

export type ProposalPayload = {
  client_id: number;
  property_id: number;
  /** Mayor a 0. */
  amount: number;
  currency?: PropertyCurrency;
  notes?: string | null;
};
export type ProposalUpdatePayload = Partial<{
  amount: number;
  currency: PropertyCurrency;
  status: ProposalStatus;
  notes: string | null;
}>;

// ---------------------------------------------------------------------------
// Historial. Las manuales las carga un usuario; las automáticas las genera la API.
// ---------------------------------------------------------------------------

export type ManualActivityKind = "nota" | "llamada" | "whatsapp" | "email" | "reunion";
export type AutoActivityKind =
  | "interes_agregado"
  | "interes_actualizado"
  | "interes_eliminado"
  | "visita_programada"
  | "visita_actualizada"
  | "visita_eliminada"
  | "propuesta_creada"
  | "propuesta_actualizada"
  | "propuesta_eliminada"
  | "cliente_compartido"
  | "propietario_asignado"
  | "propietario_quitado"
  | "cliente_creado"
  | "cliente_reasignado"
  | "cliente_actualizado"
  | "cliente_eliminado"
  | "propiedad_creada"
  | "propiedad_actualizada"
  | "propiedad_eliminada"
  | "publicacion_portal"
  | "consulta_portal";
export type ActivityKind = ManualActivityKind | AutoActivityKind;

export const MANUAL_ACTIVITY_LABELS: Record<ManualActivityKind, string> = {
  nota: "Nota",
  llamada: "Llamada",
  whatsapp: "WhatsApp",
  email: "Email",
  reunion: "Reunión"
};
export const ACTIVITY_KIND_LABELS: Record<ActivityKind, string> = {
  ...MANUAL_ACTIVITY_LABELS,
  interes_agregado: "Interés",
  interes_actualizado: "Interés",
  interes_eliminado: "Interés",
  visita_programada: "Visita",
  visita_actualizada: "Visita",
  visita_eliminada: "Visita",
  propuesta_creada: "Propuesta",
  propuesta_actualizada: "Propuesta",
  propuesta_eliminada: "Propuesta",
  cliente_compartido: "Compartido",
  propietario_asignado: "Propietario",
  propietario_quitado: "Propietario",
  cliente_creado: "Cliente",
  cliente_reasignado: "Cliente",
  cliente_actualizado: "Cliente",
  cliente_eliminado: "Cliente",
  propiedad_creada: "Propiedad",
  propiedad_actualizada: "Propiedad",
  propiedad_eliminada: "Propiedad",
  publicacion_portal: "Publicación en portal",
  consulta_portal: "Consulta de portal"
};

export type Activity = {
  id: number;
  kind: ActivityKind;
  /** Texto completo, ya redactado (incluye cliente, propiedad, fechas en hora de Argentina). */
  description: string;
  /** Solo las manuales se pueden borrar, y solo su autor o un admin (si no: 403; automáticas: 409). */
  is_manual: boolean;
  client: ClientRef | null;
  property: PropertyRef | null;
  user: UserRef | null;
  occurred_at: string;
  created_at: string;
};

/** Hay que mandar client_id, property_id o ambos (si no: 422 en client_id). */
export type ActivityPayload = {
  kind: ManualActivityKind;
  description: string;
  client_id?: number;
  property_id?: number;
  occurred_at?: string;
};

export type ActivityFilters = {
  client_id?: number;
  property_id?: number;
  user_id?: number;
  kind?: ActivityKind;
  /** ISO con zona, incluido. */
  date_from?: string;
  /** ISO con zona, excluido. */
  date_to?: string;
  page?: number;
  page_size?: number;
};
