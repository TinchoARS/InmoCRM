/**
 * Cliente HTTP del navegador. Todas las llamadas van al proxy de Next (/api/backend/*),
 * que agrega el token de la sesión. Nunca llamar al backend directo desde el navegador.
 */

export const API_BASE = "/api/backend";

/** Error de validación de FastAPI/Pydantic (422). */
export type FieldError = {
  loc: (string | number)[];
  msg: string;
  type?: string;
  ctx?: Record<string, unknown>;
};

/** Traduce los errores de Pydantic más comunes; si no conoce el tipo, deja el texto original. */
export function translateFieldError(error: FieldError): string {
  const ctx = error.ctx ?? {};
  switch (error.type) {
    case "missing":
      return "Este campo es obligatorio";
    case "string_too_short":
      return Number(ctx.min_length) === 1 ? "Este campo es obligatorio" : `Tiene que tener al menos ${ctx.min_length} caracteres`;
    case "string_too_long":
      return `Puede tener hasta ${ctx.max_length} caracteres`;
    case "literal_error":
    case "enum":
      return "Elegí una opción válida";
    case "greater_than":
      return `Tiene que ser mayor a ${ctx.gt}`;
    case "greater_than_equal":
      return `Tiene que ser ${ctx.ge} o más`;
    case "less_than":
      return `Tiene que ser menor a ${ctx.lt}`;
    case "less_than_equal":
      return `Tiene que ser ${ctx.le} o menos`;
    case "int_parsing":
    case "int_from_float":
      return "Ingresá un número entero";
    case "float_parsing":
    case "decimal_parsing":
      return "Ingresá un número";
    case "value_error":
      return /email/i.test(error.msg) ? "Ingresá un email válido" : error.msg.replace(/^Value error, /, "");
    default:
      return error.msg;
  }
}

export class ApiError extends Error {
  readonly status: number;
  /** Errores por campo cuando el backend responde 422: { title: "Este campo es obligatorio" }. */
  readonly fieldErrors: Record<string, string>;
  /** Cuerpo JSON de la respuesta, para errores con datos extra (ej. el 409 de visitas con `conflicts`). */
  readonly body: unknown;

  constructor(status: number, message: string, fieldErrors: Record<string, string> = {}, body: unknown = null) {
    super(message);
    this.name = "ApiError";
    this.status = status;
    this.fieldErrors = fieldErrors;
    this.body = body;
  }
}

function parseErrorBody(status: number, body: unknown, fallback: string): ApiError {
  const detail = (body as { detail?: unknown } | null)?.detail;

  if (typeof detail === "string") {
    return new ApiError(status, detail, {}, body);
  }

  if (Array.isArray(detail)) {
    const fieldErrors: Record<string, string> = {};
    for (const item of detail as FieldError[]) {
      // loc = ["body", "title"] o ["query", "status"]: el último elemento es el campo.
      const field = item.loc?.filter((part) => part !== "body" && part !== "query").join(".");
      if (field && !fieldErrors[field]) fieldErrors[field] = translateFieldError(item);
    }
    return new ApiError(status, "Revisá los datos marcados", fieldErrors);
  }

  return new ApiError(status, fallback);
}

function handleUnauthorized(status: number) {
  if (status === 401 && typeof window !== "undefined") {
    const callbackUrl = encodeURIComponent(window.location.pathname + window.location.search);
    window.location.href = `/login?expired=1&callbackUrl=${callbackUrl}`;
  }
}

/**
 * fetch JSON contra el backend. Lanza ApiError con el mensaje del backend.
 * Ante 401 (sesión vencida) redirige al login.
 */
export async function apiRequest<T>(
  path: string,
  init: RequestInit & { json?: unknown } = {},
  fallbackMessage = "No se pudo completar la operación"
): Promise<T> {
  const { json, headers, ...rest } = init;
  const requestHeaders = new Headers(headers);
  if (json !== undefined) requestHeaders.set("Content-Type", "application/json");

  const response = await fetch(`${API_BASE}${path}`, {
    cache: "no-store",
    ...rest,
    headers: requestHeaders,
    body: json !== undefined ? JSON.stringify(json) : rest.body
  });

  if (!response.ok) {
    handleUnauthorized(response.status);
    const body = await response.json().catch(() => null);
    throw parseErrorBody(response.status, body, fallbackMessage);
  }

  if (response.status === 204) return undefined as T;
  return (await response.json()) as T;
}

/**
 * Subida multipart con progreso (fetch no informa el progreso de subida).
 * `onProgress` recibe un valor entre 0 y 1.
 */
export function uploadWithProgress<T>(
  path: string,
  formData: FormData,
  onProgress?: (fraction: number) => void,
  fallbackMessage = "No se pudieron subir los archivos"
): { promise: Promise<T>; abort: () => void } {
  const xhr = new XMLHttpRequest();

  const promise = new Promise<T>((resolve, reject) => {
    xhr.open("POST", `${API_BASE}${path}`);
    xhr.responseType = "json";

    xhr.upload.onprogress = (event) => {
      if (event.lengthComputable) onProgress?.(event.loaded / event.total);
    };
    xhr.onload = () => {
      if (xhr.status >= 200 && xhr.status < 300) {
        onProgress?.(1);
        resolve(xhr.response as T);
        return;
      }
      handleUnauthorized(xhr.status);
      reject(parseErrorBody(xhr.status, xhr.response, fallbackMessage));
    };
    xhr.onerror = () => reject(new ApiError(0, "Sin conexión con el servidor"));
    xhr.onabort = () => reject(new ApiError(0, "Subida cancelada"));

    xhr.send(formData);
  });

  return { promise, abort: () => xhr.abort() };
}
