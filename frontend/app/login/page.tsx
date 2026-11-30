"use client";

import type { FormEvent } from "react";
import { Suspense, useState } from "react";
import { ArrowRight } from "lucide-react";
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
    <main className="grid min-h-dvh place-items-center bg-[radial-gradient(ellipse_at_top_left,#f1ddcf,transparent_60%)] px-4 py-6 sm:p-8">
      <section aria-labelledby="login-title" className="grid w-full max-w-[960px] overflow-hidden rounded-[1.5rem] border border-line bg-surface shadow-lifted md:grid-cols-2">
        <div className="relative isolate flex min-h-36 items-end bg-forest-deep p-5 sm:p-7 md:min-h-[540px] md:p-9">
          <img src="/assets/arquitectura-salta.webp" alt="" className="absolute inset-0 -z-20 size-full object-cover object-center" />
          <div aria-hidden="true" className="absolute inset-0 -z-10 bg-gradient-to-t from-forest-deep/95 via-forest-deep/50 to-transparent md:via-forest-deep/15" />
          <img src="/assets/logo-zorba-white.png" alt="Zorba Bienes Raíces" className="h-auto w-40 md:w-56" />
        </div>
        <div className="flex min-w-0 flex-col justify-center p-5 sm:p-8 lg:px-12">
          <h1 id="login-title" className="page-title">Ingresar al CRM</h1>
          <p className="mb-6 mt-2 text-sm text-secondary">Acceso para el equipo de Zorba Bienes Raíces.</p>

          {searchParams.get("expired") === "1" && (
            <p role="status" className="mb-4 rounded-xl border border-honey/25 bg-honey-soft px-4 py-3 text-sm text-honey">
              Tu sesión venció, ingresá de nuevo.
            </p>
          )}
          <form className="space-y-4" onSubmit={handleSubmit}>
            <label className="grid gap-2 text-sm font-semibold">
              Email
              <Input value={email} onChange={(event) => setEmail(event.target.value)} type="email" autoComplete="username" className="font-normal" required />
            </label>
            <label className="grid gap-2 text-sm font-semibold">
              Contraseña
              <Input value={password} onChange={(event) => setPassword(event.target.value)} type="password" autoComplete="current-password" className="font-normal" required />
            </label>
            {error && <p role="alert" className="rounded-xl bg-danger-soft px-3 py-2 text-sm text-danger">{error}</p>}
            <Button type="submit" disabled={loading} className="min-h-12 w-full gap-2">
              {loading ? "Ingresando…" : "Entrar"} <ArrowRight size={17} aria-hidden="true" />
            </Button>
          </form>
        </div>
      </section>
    </main>
  );
}
