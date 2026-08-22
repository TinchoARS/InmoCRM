export type PropertyOperationType = "venta" | "alquiler" | "alquiler_temporal";
export type PropertyType = "departamento" | "casa" | "ph" | "terreno" | "local" | "oficina";
export type PropertyStatus = "disponible" | "reservada" | "vendida" | "alquilada" | "pausada";
export type PropertyCurrency = "USD" | "ARS";

export type Property = {
  id: number;
  title: string;
  address: string;
  city: string;
  operation_type: PropertyOperationType;
  property_type: PropertyType;
  status: PropertyStatus;
  price: number | null;
  currency: PropertyCurrency;
  bedrooms: number | null;
  bathrooms: number | null;
  area_m2: number | null;
  description: string | null;
  cover_image_url: string | null;
  created_at: string;
  updated_at: string;
};

export type PropertyListResponse = {
  items: Property[];
  total: number;
  page: number;
  page_size: number;
};

export type PropertyFormData = {
  title: string;
  address: string;
  city: string;
  operation_type: PropertyOperationType;
  property_type: PropertyType;
  status: PropertyStatus;
  price: string;
  currency: PropertyCurrency;
  bedrooms: string;
  bathrooms: string;
  area_m2: string;
  description: string;
  cover_image: File | null;
};

export type PropertyFilters = {
  q: string;
  status: PropertyStatus | "";
  operation_type: PropertyOperationType | "";
  property_type: PropertyType | "";
  page: number;
};

export const PROPERTY_OPERATION_LABELS: Record<PropertyOperationType, string> = {
  venta: "Venta",
  alquiler: "Alquiler",
  alquiler_temporal: "Alquiler temporal"
};

export const PROPERTY_TYPE_LABELS: Record<PropertyType, string> = {
  departamento: "Departamento",
  casa: "Casa",
  ph: "PH",
  terreno: "Terreno",
  local: "Local",
  oficina: "Oficina"
};

export const PROPERTY_STATUS_LABELS: Record<PropertyStatus, string> = {
  disponible: "Disponible",
  reservada: "Reservada",
  vendida: "Vendida",
  alquilada: "Alquilada",
  pausada: "Pausada"
};

export const PROPERTY_CURRENCY_LABELS: Record<PropertyCurrency, string> = {
  USD: "USD",
  ARS: "ARS"
};

export const EMPTY_PROPERTY_FORM: PropertyFormData = {
  title: "",
  address: "",
  city: "Buenos Aires",
  operation_type: "venta",
  property_type: "departamento",
  status: "disponible",
  price: "",
  currency: "USD",
  bedrooms: "",
  bathrooms: "",
  area_m2: "",
  description: "",
  cover_image: null
};
