import type { UserRef } from "@/types/crm";
import type { PropertyOperationType, PropertyStatus } from "@/types/property";

export type ClientType = "comprador" | "inquilino" | "propietario";
export type ClientStatus = "prospecto" | "activo" | "inactivo" | "cerrado";
export type ClientSource = "web" | "zonaprop" | "facebook" | "whatsapp" | "referido";
/** mine: los míos y los compartidos conmigo (por defecto). all: todos (solo admin). */
export type ClientScope = "mine" | "all";

/** Propiedad de la que un cliente propietario es dueño. */
export type OwnedProperty = {
  id: number;
  address: string;
  operation_type: PropertyOperationType;
  status: PropertyStatus;
};

export type Client = {
  id: number;
  first_name: string;
  /** Opcional: "" si no se cargó. */
  last_name: string;
  email: string | null;
  phone: string;
  client_type: ClientType;
  status: ClientStatus;
  source: ClientSource;
  notes: string | null;
  /** Quien lo cargó: es su dueño. null si ese usuario se borró. */
  owner: UserRef | null;
  /** Compañeros con los que el dueño lo compartió (lo ven y lo editan). */
  shared_with: UserRef[];
  /** Solo propietarios: sus propiedades ([] en los demás). */
  owned_properties: OwnedProperty[];
  created_at: string;
  updated_at: string;
};

export type ClientListResponse = {
  items: Client[];
  total: number;
  page: number;
  page_size: number;
};

/** Obligatorios: first_name y phone (mínimo 6 caracteres). */
export type ClientFormData = {
  first_name: string;
  last_name: string;
  email: string;
  phone: string;
  client_type: ClientType;
  status: ClientStatus;
  source: ClientSource;
  notes: string;
  /** Solo se envía si client_type es "propietario". */
  owned_properties: OwnedProperty[];
};

export type ClientFilters = {
  q: string;
  status: ClientStatus | "";
  client_type: ClientType | "";
  source: ClientSource | "";
  scope: ClientScope;
  page: number;
};

export const CLIENT_TYPE_LABELS: Record<ClientType, string> = {
  comprador: "Comprador",
  inquilino: "Inquilino",
  propietario: "Propietario"
};

export const CLIENT_STATUS_LABELS: Record<ClientStatus, string> = {
  prospecto: "Prospecto",
  activo: "Activo",
  inactivo: "Inactivo",
  cerrado: "Cerrado"
};

export const CLIENT_SOURCE_LABELS: Record<ClientSource, string> = {
  web: "Web",
  zonaprop: "Zonaprop",
  facebook: "Facebook",
  whatsapp: "WhatsApp",
  referido: "Referido"
};

export const EMPTY_CLIENT_FORM: ClientFormData = {
  first_name: "",
  last_name: "",
  email: "",
  phone: "",
  client_type: "comprador",
  status: "prospecto",
  source: "web",
  notes: "",
  owned_properties: []
};

/** Nombre para mostrar (el apellido es opcional). */
export function clientFullName(client: Pick<Client, "first_name" | "last_name">) {
  return `${client.first_name} ${client.last_name}`.trim();
}

/** El dueño o un admin puede compartirlo y borrarlo. */
export function canManageClient(client: Client, user: { id: string; isAdmin: boolean }) {
  return user.isAdmin || client.owner?.id === Number(user.id);
}
