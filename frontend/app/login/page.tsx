"use client";

import type { FormEvent } from "react";
import { Suspense, useState } from "react";
import { useSearchParams } from "next/navigation";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { authenticate } from "./actions";

export default function LoginPage() {
  return (
    <Suspense fallback={<main className="grid min-h-screen place-items-center" role="status">Cargando…</main>}>
      <LoginForm />
    </Suspense>
  );
}

function getCallbackPath(value: string | null) {
  if (value?.startsWith("/") && !value.startsWith("//")) {
    const destination = new URL(value, window.location.origin);
    if (destination.origin === window.location.origin) return destination.href;
  }
  return "/dashboard";
}

const connectionError = "El servidor no responde. Probá de nuevo en unos minutos.";

function LoginForm() {
  const searchParams = useSearchParams();
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [loading, setLoading] = useState(false);

  async function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setLoading(true);
    setError(null);

    try {
      const callbackUrl = getCallbackPath(searchParams.get("callbackUrl"));
      const result = await authenticate(email, password);
      if (result === "invalid_credentials") {
        setError("El email o la contraseña son incorrectos.");
      } else if (result === "unavailable") {
        setError(connectionError);
      } else {
        window.location.assign(callbackUrl);
        return;
      }
    } catch {
      setError(connectionError);
    }
    setLoading(false);
  }

  return (
    <main className="flex min-h-screen items-center justify-center px-6">
      <section className="w-full max-w-md rounded-3xl border border-white/10 bg-white/5 p-6 shadow-[0_30px_90px_rgba(0,0,0,0.45)] backdrop-blur sm:p-8">
        <img
          src="/assets/logo-zorba-white.png"
          alt="Zorba Bienes Raíces"
          className="mb-8 w-56"
        />
        <p className="mb-2 text-xs uppercase tracking-[0.28em] text-stone-400">
          Acceso interno
        </p>
        <h1 className="mb-2 text-3xl font-semibold">Ingresar al CRM</h1>
        <p className="mb-8 text-sm leading-6 text-stone-400">
          Panel operativo para administrar clientes, propiedades, agenda y seguimiento.
        </p>

        {searchParams.get("expired") === "1" && (
          <p role="status" className="mb-4 rounded-2xl border border-amber-300/25 bg-amber-300/10 px-4 py-3 text-sm text-amber-100">
            Tu sesión venció, ingresá de nuevo
          </p>
        )}
        <form className="space-y-4" onSubmit={handleSubmit}>
          <label className="grid gap-2 text-sm">
            Email
            <Input value={email} onChange={(event) => setEmail(event.target.value)} type="email" autoComplete="username" className="text-base" required />
          </label>
          <label className="grid gap-2 text-sm">
            Contraseña
            <Input value={password} onChange={(event) => setPassword(event.target.value)} type="password" autoComplete="current-password" className="text-base" required />
          </label>
          {error && <p role="alert" className="text-sm text-red-300">{error}</p>}
          <Button type="submit" disabled={loading} className="min-h-11 w-full disabled:opacity-70">
            {loading ? "Ingresando..." : "Entrar"}
          </Button>
        </form>
      </section>
    </main>
  );
}
