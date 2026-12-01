/** Portales inmobiliarios (hoy solo Zonaprop). Contrato de backend/app/schemas/portal.py. */

export type PortalName = "zonaprop";
export type PublicationStatus = "online" | "offline" | "procesando" | "error";

export type PortalMessage = {
  type: "error" | "warning" | "info";
  code: string | null;
  text: string;
};

/** GET/PUT /portals/zonaprop: cuenta de la inmobiliaria en el portal. */
export type PortalAccount = {
  portal: PortalName;
  name: string;
  /** El servidor tiene las credenciales de integrador. Sin esto no se puede hacer nada más. */
  enabled: boolean;
  environment: "sandbox" | "production";
  /** Ya se cargaron los datos de la cuenta (agency_code y contacto). */
  configured: boolean;
  agency_code: string | null;
  contact_name: string | null;
  contact_email: string | null;
  contact_phone: string | null;
  default_plan: string | null;
  /** La inmobiliaria autorizó al CRM en Zonaprop (botón "Login" + "Verificar"). */
  associated: boolean;
  associated_at: string | null;
  leads_synced_at: string | null;
  last_error: string | null;
  /**
   * Script del botón "Login" de Zonaprop. Se usa así: un `<div id="opennavent"></div>` en la
   * página y este script cargado después (next/script). null si falta el código de integrador.
   */
  login_script_url: string | null;
  /** El servidor puede recibir consultas al instante (callbacks). */
  callbacks_ready: boolean;
};

/** Body de PUT /portals/zonaprop (solo admin). */
export type PortalAccountPayload = {
  /** Letras, números y . _ @ - (2 a 80). Cambiarlo obliga a volver a asociar. */
  agency_code: string;
  contact_name: string;
  contact_email: string;
  /** 6 a 30 caracteres. */
  contact_phone: string;
  default_plan: string | null;
};

export type PortalPlan = { name: string; available: number | null };
export type PortalOption = { id: string; name: string };
export type PortalOptions = { plans: PortalPlan[]; property_types: PortalOption[] };
export type PortalLocation = { id: string; name: string; full_name: string | null };

export type Publication = {
  id: number;
  portal: PortalName;
  listing_code: string;
  status: PublicationStatus;
  plan: string;
  title: string | null;
  property_type_id: string;
  location_id: string;
  location_name: string | null;
  portal_listing_id: string | null;
  messages: PortalMessage[];
  last_error: string | null;
  /** La propiedad cambió (datos o fotos) y el aviso todavía no se actualizó. */
  outdated: boolean;
  published_at: string | null;
  unpublished_at: string | null;
  synced_at: string | null;
  checked_at: string | null;
};

/** Valores para precargar el formulario de publicación. */
export type PublicationDraft = {
  title: string;
  plan: string | null;
  property_type_id: string | null;
  location_id: string | null;
  location_name: string | null;
};

/** GET /properties/{id}/portals devuelve una lista de estos (uno por portal). */
export type PropertyPortalStatus = {
  portal: PortalName;
  name: string;
  enabled: boolean;
  /** El usuario puede publicar, actualizar y despublicar (quien la cargó o un admin). */
  can_manage: boolean;
  publication: Publication | null;
  draft: PublicationDraft;
  /** Lo que impide publicar: si hay alguno, el botón Publicar va deshabilitado. */
  problems: string[];
  /** Sugerencias que no impiden publicar. */
  warnings: string[];
};

/** Body de PUT /properties/{id}/portals/zonaprop. Lo que no se manda queda como estaba. */
export type PublishPayload = {
  plan?: string;
  /** Hasta 80 caracteres. Vacío: título automático. */
  title?: string;
  property_type_id?: string;
  location_id?: string;
  location_name?: string;
};

export type PortalLead = {
  id: number;
  portal: PortalName;
  /** "Consulta", "Pidió que lo llamen", "Pidió agendar una visita", ... */
  contact_type: string;
  name: string;
  email: string | null;
  phone: string | null;
  message: string | null;
  received_at: string;
  property: { id: number; name: string } | null;
  client: { id: number; name: string } | null;
};

export const PUBLICATION_STATUS_LABELS: Record<PublicationStatus, string> = {
  online: "Publicada",
  offline: "Despublicada",
  procesando: "Procesando",
  error: "Con errores"
};
