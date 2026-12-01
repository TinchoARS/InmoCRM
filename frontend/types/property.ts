export type PropertyOperationType = "venta" | "alquiler" | "alquiler_temporal";
export type PropertyType = "departamento" | "casa" | "ph" | "terreno" | "local" | "oficina";
export type PropertyStatus = "disponible" | "reservada" | "vendida" | "alquilada" | "pausada";
export type PropertyCurrency = "USD" | "ARS";

/** Usuario que cargó la propiedad (null en las cargadas antes de registrar este dato). */
export type PropertyOwner = { id: number; name: string };

export type Property = {
  id: number;
  address: string;
  city: string;
  operation_type: PropertyOperationType;
  property_type: PropertyType;
  status: PropertyStatus;
  price: number | null;
  currency: PropertyCurrency;
  bedrooms: number | null;
  bathrooms: number | null;
  /** Superficie total. */
  area_m2: number | null;
  covered_area_m2: number | null;
  /** Ambientes (como se cuentan en Argentina). */
  rooms: number | null;
  garages: number | null;
  /** Antigüedad en años; 0 = a estrenar. */
  age_years: number | null;
  /** Expensas mensuales, en pesos. */
  expenses: number | null;
  /** Coordenadas: van las dos o ninguna (422 si llega una sola). */
  latitude: number | null;
  longitude: number | null;
  description: string | null;
  created_by: PropertyOwner | null;
  created_at: string;
  updated_at: string;
};

/** Una foto de la galería. `position` 0 es la portada. */
export type PropertyImage = {
  id: number;
  position: number;
  width: number;
  height: number;
  size_bytes: number;
  content_type: string;
  urls: {
    /** Archivo original en alta calidad: solo para ver ampliado o descargar. */
    original: string;
    /** WebP de hasta 1600 px: detalle y visor. */
    large: string;
    /** WebP de hasta 480 px: listas, grillas y miniaturas. */
    thumb: string;
  };
};

/** Fila de GET /api/properties: trae solo la portada. */
export type PropertySummary = Property & {
  cover: PropertyImage | null;
  image_count: number;
  /** Si el usuario de la sesión la puede editar (datos y galería): quien la cargó o un admin. Si no, la API responde 403. */
  can_edit: boolean;
};

/** GET, POST y PATCH /api/properties/{id}: trae la galería completa ordenada. */
/** Cliente propietario de la propiedad. */
export type PropertyOwnerClient = { id: number; name: string; phone: string };

export type PropertyDetail = PropertySummary & {
  images: PropertyImage[];
  /** null si no tiene propietario o si es un cliente que el usuario no ve. */
  owner_client: PropertyOwnerClient | null;
};

export type PropertyListResponse = {
  items: PropertySummary[];
  total: number;
  page: number;
  page_size: number;
};

/** Estado del formulario (los números se editan como texto). */
export type PropertyFormData = {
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
  covered_area_m2: string;
  rooms: string;
  garages: string;
  age_years: string;
  expenses: string;
  latitude: string;
  longitude: string;
  description: string;
};

/** Body JSON de POST /api/properties y PATCH /api/properties/{id}. */
export type PropertyPayload = Omit<Property, "id" | "created_by" | "created_at" | "updated_at">;

/**
 * Filtros de GET /api/properties. Los numéricos van como texto (vacío = sin filtro) y dejan
 * afuera las propiedades que no tienen ese dato cargado.
 */
export type PropertyFilters = {
  q: string;
  operation_type: PropertyOperationType | "";
  /** Debe ser uno de STATUS_BY_OPERATION[operation_type] cuando hay operación elegida. */
  status: PropertyStatus | "";
  property_type: PropertyType | "";
  /** Dormitorios, como mínimo. */
  bedrooms_min: string;
  /** Baños, como mínimo. */
  bathrooms_min: string;
  /** Superficie en m², mínima y máxima. */
  area_min: string;
  area_max: string;
  /** Id del usuario que la cargó. */
  created_by: string;
  page: number;
};

export const EMPTY_PROPERTY_FILTERS: PropertyFilters = {
  q: "",
  operation_type: "",
  status: "",
  property_type: "",
  bedrooms_min: "",
  bathrooms_min: "",
  area_min: "",
  area_max: "",
  created_by: "",
  page: 1
};

/**
 * Estados válidos según la operación (el backend responde 422 en `status` si no coinciden).
 * Al cambiar la operación, si el estado actual no está en la lista hay que volver a "disponible".
 */
export const STATUS_BY_OPERATION: Record<PropertyOperationType, readonly PropertyStatus[]> = {
  venta: ["disponible", "reservada", "vendida", "pausada"],
  alquiler: ["disponible", "reservada", "alquilada", "pausada"],
  alquiler_temporal: ["disponible", "reservada", "alquilada", "pausada"]
};

export const PROPERTY_OPERATION_LABELS: Record<PropertyOperationType, string> = {
  venta: "Venta",
  alquiler: "Alquiler",
  alquiler_temporal: "Temporario"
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
  covered_area_m2: "",
  rooms: "",
  garages: "",
  age_years: "",
  expenses: "",
  latitude: "",
  longitude: "",
  description: ""
};

/** Límites del backend (backend/app/core/config.py). */
export const PROPERTY_IMAGE_LIMITS = {
  maxMb: 25,
  maxPerUpload: 20,
  maxPerProperty: 60,
  /** JPEG primero: así iOS convierte las fotos HEIC a JPEG al elegirlas. */
  /** Tope de bytes de una tanda: Cloudflare corta los requests de más de 100 MB. */
  maxBatchMb: 90,
  accept: "image/jpeg,image/png,image/webp,.heic,.heif,image/heic,image/heif",
  /** Formatos que acepta el backend: HEIC/HEIF/AVIF (iPhone) se convierten a JPEG al subir. */
  allowedTypes: ["image/jpeg", "image/png", "image/webp", "image/heic", "image/heif", "image/avif"]
} as const;
