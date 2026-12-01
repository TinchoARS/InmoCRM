import { apiRequest } from "@/lib/http";
import type {
  PortalAccount,
  PortalAccountPayload,
  PortalLead,
  PortalLocation,
  PortalOptions,
  PropertyPortalStatus,
  PublishPayload
} from "@/types/portal";

// ---------------------------------------------------------------------------------------------
// Cuenta de Zonaprop (configuración: solo admin)
// ---------------------------------------------------------------------------------------------

export function fetchZonapropAccount() {
  return apiRequest<PortalAccount>("/portals/zonaprop", {}, "No se pudo consultar la cuenta de Zonaprop");
}

/** Solo admin (403 si no). 422 si el código o el email no son válidos. */
export function saveZonapropAccount(payload: PortalAccountPayload) {
  return apiRequest<PortalAccount>(
    "/portals/zonaprop", { method: "PUT", json: payload }, "No se pudo guardar la cuenta de Zonaprop"
  );
}

/** Pregunta a Zonaprop si la inmobiliaria ya autorizó al CRM. 503 sin credenciales; 502 si Zonaprop falla. */
export function verifyZonapropAccount() {
  return apiRequest<PortalAccount>(
    "/portals/zonaprop/verify", { method: "POST" }, "No se pudo verificar la asociación con Zonaprop"
  );
}

// ---------------------------------------------------------------------------------------------
// Catálogos (503 sin credenciales; 502 si Zonaprop falla)
// ---------------------------------------------------------------------------------------------

export function fetchZonapropOptions() {
  return apiRequest<PortalOptions>("/portals/zonaprop/options", {}, "No se pudieron leer los planes de Zonaprop");
}

/** Sin parentId: provincias. Con parentId: el nivel siguiente (localidades, barrios). Lista vacía = último nivel. */
export function fetchZonapropLocations(parentId?: string) {
  const query = parentId ? `?parent_id=${encodeURIComponent(parentId)}` : "";
  return apiRequest<PortalLocation[]>(
    `/portals/zonaprop/locations${query}`, {}, "No se pudieron leer las ubicaciones de Zonaprop"
  );
}

/** Ubicaciones de Zonaprop que corresponden a las coordenadas de la propiedad. */
export function fetchZonapropLocationsAt(latitude: number, longitude: number) {
  return apiRequest<PortalLocation[]>(
    `/portals/zonaprop/locations/at?lat=${latitude}&lng=${longitude}`, {}, "No se pudo buscar la ubicación en Zonaprop"
  );
}

// ---------------------------------------------------------------------------------------------
// Publicación de una propiedad
// ---------------------------------------------------------------------------------------------

export function fetchPropertyPortals(propertyId: number) {
  return apiRequest<PropertyPortalStatus[]>(
    `/properties/${propertyId}/portals`, {}, "No se pudo consultar el estado en los portales"
  );
}

/**
 * Publica o actualiza el aviso. 409: falta algo (detail en español) o no quedan avisos del plan.
 * 422: falta elegir plan, tipo o ubicación. 502: Zonaprop rechazó o falló (el detalle queda en
 * publication.messages al volver a consultar). 403: no la puede editar.
 */
export function publishToZonaprop(propertyId: number, payload: PublishPayload) {
  return apiRequest<PropertyPortalStatus>(
    `/properties/${propertyId}/portals/zonaprop`, { method: "PUT", json: payload }, "No se pudo publicar en Zonaprop"
  );
}

export function unpublishFromZonaprop(propertyId: number) {
  return apiRequest<PropertyPortalStatus>(
    `/properties/${propertyId}/portals/zonaprop`, { method: "DELETE" }, "No se pudo despublicar de Zonaprop"
  );
}

/** Consulta a Zonaprop el estado del aviso (online, errores, fotos que no pudo descargar). */
export function refreshZonapropStatus(propertyId: number) {
  return apiRequest<PropertyPortalStatus>(
    `/properties/${propertyId}/portals/zonaprop/refresh`, { method: "POST" }, "No se pudo consultar el aviso en Zonaprop"
  );
}

// ---------------------------------------------------------------------------------------------
// Consultas
// ---------------------------------------------------------------------------------------------

/**
 * Trae las consultas nuevas de Zonaprop. Llamarla al abrir el inicio y la lista de clientes, sin
 * bloquear la pantalla: sin configuración devuelve { imported: 0 }. Si imported > 0, recargar.
 */
export function syncZonapropLeads(force = false) {
  // Sin force, el backend no vuelve a consultar a Zonaprop si lo hizo hace menos de 2 minutos.
  return apiRequest<{ imported: number }>(
    `/portals/zonaprop/leads/sync${force ? "?force=true" : ""}`, { method: "POST" },
    "No se pudieron traer las consultas de Zonaprop"
  );
}

/** Últimas consultas de portales de los clientes que el usuario puede ver. */
export function fetchPortalLeads(limit = 10) {
  return apiRequest<PortalLead[]>(`/portals/leads?limit=${limit}`, {}, "No se pudieron leer las consultas de portales");
}
