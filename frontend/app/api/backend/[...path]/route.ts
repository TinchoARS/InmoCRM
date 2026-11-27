/**
 * Proxy del navegador al backend: /api/backend/<ruta> -> API_URL/api/<ruta>.
 *
 * Agrega el token del backend que vive en la cookie de sesión cifrada, así el navegador nunca lo
 * ve y no hace falta CORS. El cuerpo se reenvía como stream (sirve para subir fotos grandes).
 */
import { NextResponse, type NextRequest } from "next/server";

import { backendUrl, getAccessToken } from "@/lib/server/backend";

export const dynamic = "force-dynamic";

const FORWARDED_REQUEST_HEADERS = ["content-type", "accept"];
const FORWARDED_RESPONSE_HEADERS = ["content-type", "cache-control"];

type Context = { params: Promise<{ path: string[] }> };

async function proxy(request: NextRequest, { params }: Context): Promise<Response> {
  const accessToken = await getAccessToken(request);
  if (!accessToken) {
    return NextResponse.json({ detail: "Sesión vencida" }, { status: 401 });
  }

  const { path } = await params;
  if (path.some((segment) => segment === ".." || segment === "." || segment === "")) {
    return NextResponse.json({ detail: "Ruta inválida" }, { status: 400 });
  }

  const target = `${backendUrl}/api/${path.map(encodeURIComponent).join("/")}${request.nextUrl.search}`;

  const headers = new Headers({ Authorization: `Bearer ${accessToken}` });
  for (const name of FORWARDED_REQUEST_HEADERS) {
    const value = request.headers.get(name);
    if (value) headers.set(name, value);
  }

  const hasBody = request.method !== "GET" && request.method !== "HEAD";
  let upstream: Response;
  try {
    upstream = await fetch(target, {
      method: request.method,
      headers,
      body: hasBody ? request.body : undefined,
      cache: "no-store",
      redirect: "manual",
      // Necesario para enviar un ReadableStream como body.
      ...(hasBody ? { duplex: "half" } : {})
    } as RequestInit);
  } catch {
    return NextResponse.json({ detail: "No se pudo conectar con el servidor" }, { status: 502 });
  }

  const responseHeaders = new Headers();
  for (const name of FORWARDED_RESPONSE_HEADERS) {
    const value = upstream.headers.get(name);
    if (value) responseHeaders.set(name, value);
  }

  return new Response(upstream.status === 204 ? null : upstream.body, {
    status: upstream.status,
    headers: responseHeaders
  });
}

export { proxy as GET, proxy as POST, proxy as PUT, proxy as PATCH, proxy as DELETE };
