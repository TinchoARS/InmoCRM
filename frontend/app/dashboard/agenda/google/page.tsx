"use client";

import { Suspense, useEffect, useRef, useState } from "react";
import Link from "next/link";
import { useRouter, useSearchParams } from "next/navigation";
import { Card } from "@/components/ui/card";
import { finishGoogleConnection } from "@/lib/google-calendar-api";
import { ApiError } from "@/lib/http";
import type { GoogleSyncResult } from "@/types/google-calendar";

const agendaPath = "/dashboard/agenda";

export default function GoogleCalendarPage() {
  return <section className="grid min-w-0 max-w-xl gap-4">
    <h1 className="text-3xl font-semibold tracking-tight sm:text-4xl">Google Calendar</h1>
    <Card className="grid min-w-0 gap-4 p-4">
      <Suspense fallback={<Connecting />}>
        <GoogleCalendarCallback />
      </Suspense>
    </Card>
  </section>;
}

function Connecting() {
  return <p role="status" className="text-sm text-stone-300">Conectando tu Google Calendar…</p>;
}

function GoogleCalendarCallback() {
  const params = useSearchParams();
  const router = useRouter();
  const code = params.get("code");
  const state = params.get("state");
  const googleError = params.get("error");
  const request = useRef<Promise<GoogleSyncResult> | null>(null);
  const [result, setResult] = useState<GoogleSyncResult>();
  const [error, setError] = useState("");

  useEffect(() => {
    if (googleError || !code || !state) return;

    let active = true;
    // El segundo efecto de StrictMode reutiliza la petición del código de un solo uso.
    request.current ??= finishGoogleConnection(code, state);
    request.current.then(response => {
      if (active) setResult(response);
    }).catch((cause: unknown) => {
      if (active) setError(cause instanceof ApiError ? cause.message : "No se pudo conectar Google Calendar.");
    });
    return () => { active = false; };
  }, [code, state, googleError]);

  const parameterError = googleError === "access_denied"
    ? "No diste permiso en Google. Podés intentarlo de nuevo desde la agenda."
    : googleError || !code || !state
      ? "No se pudo completar la conexión con Google. Volvé a intentarlo desde la agenda."
      : "";
  const message = parameterError || error;

  useEffect(() => {
    if (!result || message) return;
    const timeout = window.setTimeout(() => router.replace(agendaPath), 2000);
    return () => window.clearTimeout(timeout);
  }, [result, message, router]);

  if (!message && !result) return <Connecting />;

  return <>
    {message ? <p role="alert" className="text-sm text-red-200 [overflow-wrap:anywhere]">{message}</p>
      : result && <div role="status" className="grid gap-2 text-sm [overflow-wrap:anywhere]">
        <p>Listo, conectaste {result.google_email ?? "tu cuenta de Google"}. {result.synced === 1 ? "Se copió 1 visita." : `Se copiaron ${result.synced} visitas.`}</p>
        {result.failed > 0 && <p className="text-amber-200">{result.failed === 1 ? "1 visita quedó con error." : `${result.failed} visitas quedaron con error.`}</p>}
      </div>}
    <Link href={agendaPath}
      className="inline-flex min-h-11 items-center justify-self-start rounded-2xl bg-white px-4 text-sm font-medium text-slate-950 hover:opacity-90">
      Volver a la agenda
    </Link>
  </>;
}
