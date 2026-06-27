export type ClientType = "comprador" | "vendedor" | "inquilino" | "propietario" | "inversionista";
export type ClientStatus = "prospecto" | "activo" | "inactivo" | "cerrado";
export type ClientSource = "web" | "referido" | "portal" | "walk_in" | "otro";

export type Client = {
  id: number;
  first_name: string;
  last_name: string;
  email: string | null;
  phone: string;
  client_type: ClientType;
  status: ClientStatus;
  source: ClientSource;
  notes: string | null;
  created_at: string;
  updated_at: string;
};

export type ClientListResponse = {
  items: Client[];
  total: number;
  page: number;
  page_size: number;
};

export type ClientFormData = {
  first_name: string;
  last_name: string;
  email: string;
  phone: string;
  client_type: ClientType;
  status: ClientStatus;
  source: ClientSource;
  notes: string;
};

export type ClientFilters = {
  q: string;
  status: ClientStatus | "";
  client_type: ClientType | "";
  source: ClientSource | "";
  page: number;
};

export const CLIENT_TYPE_LABELS: Record<ClientType, string> = {
  comprador: "Comprador",
  vendedor: "Vendedor",
  inquilino: "Inquilino",
  propietario: "Propietario",
  inversionista: "Inversionista"
};

export const CLIENT_STATUS_LABELS: Record<ClientStatus, string> = {
  prospecto: "Prospecto",
  activo: "Activo",
  inactivo: "Inactivo",
  cerrado: "Cerrado"
};

export const CLIENT_SOURCE_LABELS: Record<ClientSource, string> = {
  web: "Web",
  referido: "Referido",
  portal: "Portal",
  walk_in: "Walk-in",
  otro: "Otro"
};

export const EMPTY_CLIENT_FORM: ClientFormData = {
  first_name: "",
  last_name: "",
  email: "",
  phone: "",
  client_type: "comprador",
  status: "prospecto",
  source: "otro",
  notes: ""
};
