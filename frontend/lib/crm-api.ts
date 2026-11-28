import { ApiError, apiRequest } from "@/lib/http";
import type {
  Activity,
  ActivityFilters,
  ActivityPayload,
  Interest,
  InterestPayload,
  InterestUpdatePayload,
  Paginated,
  Proposal,
  ProposalPayload,
  ProposalStatus,
  ProposalUpdatePayload,
  Visit,
  VisitFilters,
  VisitConflict,
  VisitPayload,
  VisitUpdatePayload
} from "@/types/crm";

function query(params: object) {
  const search = new URLSearchParams();
  for (const [key, value] of Object.entries(params)) {
    if (value !== undefined && value !== null && value !== "") search.set(key, String(value));
  }
  const text = search.toString();
  return text ? `?${text}` : "";
}

// Intereses -----------------------------------------------------------------

export function fetchInterests(filters: { client_id?: number; property_id?: number; page?: number } = {}) {
  return apiRequest<Paginated<Interest>>(`/interests${query(filters)}`, {}, "No se pudieron cargar los intereses");
}

/** 409 si el cliente ya tiene interés en esa propiedad. */
export function createInterest(payload: InterestPayload) {
  return apiRequest<Interest>("/interests", { method: "POST", json: payload }, "No se pudo registrar el interés");
}

export function updateInterest(id: number, payload: InterestUpdatePayload) {
  return apiRequest<Interest>(`/interests/${id}`, { method: "PATCH", json: payload }, "No se pudo actualizar el interés");
}

export function deleteInterest(id: number) {
  return apiRequest<void>(`/interests/${id}`, { method: "DELETE" }, "No se pudo quitar el interés");
}

// Visitas -------------------------------------------------------------------

export function fetchVisits(filters: VisitFilters = {}) {
  return apiRequest<Paginated<Visit>>(`/visits${query(filters)}`, {}, "No se pudieron cargar las visitas");
}

/**
 * 409 si el responsable ya tiene una visita a esa hora: el `ApiError` trae `body` con la forma
 * `VisitConflict` (usar `isVisitConflict`). Reintentar con `allow_overlap: true` para agendar igual.
 */
export function createVisit(payload: VisitPayload) {
  return apiRequest<Visit>("/visits", { method: "POST", json: payload }, "No se pudo agendar la visita");
}

/** Mismo 409 que `createVisit` al reprogramar, cambiar de responsable o volver a "programada". */
export function updateVisit(id: number, payload: VisitUpdatePayload) {
  return apiRequest<Visit>(`/visits/${id}`, { method: "PATCH", json: payload }, "No se pudo actualizar la visita");
}

/** Solo admin. Lo habitual es cancelarla con `updateVisit(id, { status: "cancelada" })`. */
export function deleteVisit(id: number) {
  return apiRequest<void>(`/visits/${id}`, { method: "DELETE" }, "No se pudo eliminar la visita");
}

// Propuestas ----------------------------------------------------------------

export function fetchProposals(
  filters: { client_id?: number; property_id?: number; status?: ProposalStatus; page?: number } = {}
) {
  return apiRequest<Paginated<Proposal>>(`/proposals${query(filters)}`, {}, "No se pudieron cargar las propuestas");
}

export function createProposal(payload: ProposalPayload) {
  return apiRequest<Proposal>("/proposals", { method: "POST", json: payload }, "No se pudo cargar la propuesta");
}

export function updateProposal(id: number, payload: ProposalUpdatePayload) {
  return apiRequest<Proposal>(`/proposals/${id}`, { method: "PATCH", json: payload }, "No se pudo actualizar la propuesta");
}

/** Solo admin. Lo habitual es marcarla como retirada o rechazada. */
export function deleteProposal(id: number) {
  return apiRequest<void>(`/proposals/${id}`, { method: "DELETE" }, "No se pudo eliminar la propuesta");
}

// Historial -----------------------------------------------------------------

/** De lo más nuevo a lo más viejo. */
export function fetchActivities(filters: ActivityFilters = {}) {
  return apiRequest<Paginated<Activity>>(`/activities${query(filters)}`, {}, "No se pudo cargar el historial");
}

export function createActivity(payload: ActivityPayload) {
  return apiRequest<Activity>("/activities", { method: "POST", json: payload }, "No se pudo guardar la actividad");
}

export function deleteActivity(id: number) {
  return apiRequest<void>(`/activities/${id}`, { method: "DELETE" }, "No se pudo borrar la actividad");
}

/** true si el error es el 409 por choque de horarios de `createVisit` / `updateVisit`. */
export function isVisitConflict(error: unknown): error is ApiError & { body: VisitConflict } {
  return (
    error instanceof ApiError &&
    error.status === 409 &&
    Array.isArray((error.body as { conflicts?: unknown } | null)?.conflicts)
  );
}
