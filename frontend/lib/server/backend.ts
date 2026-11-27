// Solo para código del servidor (route handlers y server components).
import { getToken } from "next-auth/jwt";
import { headers } from "next/headers";

export const backendUrl = process.env.API_URL ?? "http://localhost:8000";

const configuredUrl = process.env.AUTH_URL ?? process.env.NEXTAUTH_URL;

/**
 * Auth.js usa el nombre de cookie `__Secure-…` cuando el sitio se sirve por HTTPS. Si no hay URL
 * configurada se deduce del request (detrás de un proxy, de `x-forwarded-proto`).
 */
function usesSecureCookie(requestHeaders: Headers, requestUrl?: string): boolean {
  if (configuredUrl) return configuredUrl.startsWith("https://");
  const forwarded = requestHeaders.get("x-forwarded-proto")?.split(",")[0]?.trim();
  if (forwarded) return forwarded === "https";
  return requestUrl ? new URL(requestUrl).protocol === "https:" : false;
}

/** Token del backend guardado en la cookie de sesión cifrada, o null si no hay sesión válida. */
export async function getAccessToken(req?: Request): Promise<string | null> {
  const requestHeaders = req?.headers ?? new Headers(await headers());
  const token = await getToken({
    req: { headers: requestHeaders },
    secret: process.env.AUTH_SECRET ?? process.env.NEXTAUTH_SECRET,
    secureCookie: usesSecureCookie(requestHeaders, req?.url)
  });

  if (!token?.accessToken || !token.accessTokenExpires || Date.now() >= token.accessTokenExpires) {
    return null;
  }
  return token.accessToken;
}

/** fetch al backend desde un server component, con el token de la sesión actual. */
export async function backendFetch(path: string, init: RequestInit = {}): Promise<Response> {
  const accessToken = await getAccessToken();
  const requestHeaders = new Headers(init.headers);
  if (accessToken) {
    requestHeaders.set("Authorization", `Bearer ${accessToken}`);
  }
  return fetch(`${backendUrl}${path}`, { cache: "no-store", ...init, headers: requestHeaders });
}
