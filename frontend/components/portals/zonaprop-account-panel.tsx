"use client";

import { useEffect, useState, type FormEvent } from "react";
import Script from "next/script";
import { useCrmMutation } from "@/components/crm/crm-dialog";
import { formatDateTime } from "@/components/crm/format";
import { Field, FieldError } from "@/components/crm/form-fields";
import { LoadError } from "@/components/crm/paged-list";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { Select } from "@/components/ui/select";
import { ApiError } from "@/lib/http";
import {
  fetchZonapropAccount, fetchZonapropOptions, saveZonapropAccount, syncZonapropLeads, verifyZonapropAccount
} from "@/lib/portals-api";
import type { PortalAccount, PortalPlan } from "@/types/portal";

const agencyCodePattern = /^[A-Za-z0-9_.@-]{2,80}$/;
const cardClass = "grid min-w-0 gap-3 p-4 [overflow-wrap:anywhere] sm:p-5";

export function ZonapropAccountPanel() {
  const [account, setAccount] = useState<PortalAccount>();
  const [error, setError] = useState("");
  const [attempt, setAttempt] = useState(0);

  useEffect(() => {
    let active = true;
    fetchZonapropAccount().then(data => {
      if (active) setAccount(data);
    }).catch(cause => {
      if (active) setError(cause instanceof ApiError ? cause.message : "No se pudo cargar la cuenta de Zonaprop.");
    });
    return () => { active = false; };
  }, [attempt]);

  return (
    <div className="grid min-w-0 gap-4">
      <header>
        <h1 className="font-display text-3xl tracking-tight sm:text-4xl">Portales</h1>
        <p className="mt-1 text-secondary">Zonaprop: publicación de avisos y consultas</p>
      </header>
      {account ? <ZonapropSettings initialAccount={account} /> : error ? (
        <LoadError message={error} onRetry={() => { setError(""); setAttempt(current => current + 1); }} />
      ) : <p role="status" className="text-sm text-secondary">Cargando la cuenta de Zonaprop…</p>}
      <Card className={cardClass}>
        <p className="text-sm text-subtle">Argenprop · Próximamente</p>
      </Card>
    </div>
  );
}

function ZonapropSettings({ initialAccount }: { initialAccount: PortalAccount }) {
  const [account, setAccount] = useState(initialAccount);
  const [plans, setPlans] = useState<PortalPlan[]>();
  const [optionsError, setOptionsError] = useState("");
  const [optionsAttempt, setOptionsAttempt] = useState(0);
  const [plan, setPlan] = useState(initialAccount.default_plan ?? "");
  const [notice, setNotice] = useState("");
  const [action, setAction] = useState<"save" | "verify" | "sync">();
  const mutation = useCrmMutation();
  const { enabled, agency_code, associated, configured, login_script_url } = account;

  useEffect(() => {
    if (!enabled) return;
    let active = true;
    fetchZonapropOptions().then(options => {
      if (active) {
        setPlans(options.plans);
        setOptionsError("");
      }
    }).catch(cause => {
      if (!active) return;
      setPlans(undefined);
      setOptionsError(cause instanceof ApiError ? cause.message : "No se pudieron cargar los planes de Zonaprop.");
    });
    return () => { active = false; };
  }, [enabled, agency_code, associated, optionsAttempt]);

  function save(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setAction("save");
    const fields = new FormData(event.currentTarget);
    const value = (name: string) => String(fields.get(name) ?? "").trim();
    const code = value("agency_code");
    const phone = value("contact_phone");
    const errors: Record<string, string> = {};
    setNotice("");
    mutation.clearErrors();
    if (!agencyCodePattern.test(code)) errors.agency_code = "Ingresá un código válido de 2 a 80 caracteres.";
    if (phone.length < 6 || phone.length > 30) errors.contact_phone = "Ingresá un teléfono de 6 a 30 caracteres.";
    if (Object.keys(errors).length) {
      mutation.setErrors(errors);
      return;
    }

    void mutation.run(async () => {
      const saved = await saveZonapropAccount({
        agency_code: code,
        contact_name: value("contact_name"),
        contact_email: value("contact_email"),
        contact_phone: phone,
        default_plan: plan.trim() || null
      });
      setAccount(saved);
      setPlan(saved.default_plan ?? "");
    }, () => setNotice("Cuenta guardada."));
  }

  function verify() {
    setAction("verify");
    setNotice("");
    void mutation.run(async () => {
      const verified = await verifyZonapropAccount();
      setAccount(verified);
      setNotice(verified.associated ? "Cuenta autorizada." : "La cuenta todavía figura sin autorizar.");
    }, () => {});
  }

  function sync() {
    setAction("sync");
    setNotice("");
    void mutation.run(async () => {
      const { imported } = await syncZonapropLeads(true);
      setNotice(imported === 0 ? "No hay consultas nuevas."
        : imported === 1 ? "Se importó 1 consulta nueva." : `Se importaron ${imported} consultas nuevas.`);
      setAccount(await fetchZonapropAccount());
    }, () => {});
  }

  const feedback = (
    <>
      {mutation.saving && <p role="status" className="text-sm text-secondary">Procesando…</p>}
      {mutation.message && <p role="alert" className="rounded-xl bg-danger-soft p-3 text-sm text-danger">{mutation.message}</p>}
      {notice && <p role="status" className="text-sm text-forest">{notice}</p>}
    </>
  );

  return (
    <div className="grid min-w-0 gap-4">
      <Card className={cardClass}>
        <h2 className="text-lg font-semibold">Cuenta de Zonaprop</h2>
        <p className="text-sm text-secondary">{account.environment === "sandbox" ? "Pruebas (sandbox)" : "Producción"}</p>
        {!enabled && (
          <p className="rounded-xl bg-muted p-3 text-sm text-secondary">
            Faltan las credenciales de integrador en el servidor (ZONAPROP_CLIENT_ID y ZONAPROP_CLIENT_SECRET).
            Pedí las credenciales a Zonaprop.
          </p>
        )}
        <form onSubmit={save}>
          <fieldset disabled={mutation.saving} className="grid min-w-0 gap-3 sm:grid-cols-2">
            <div className="grid min-w-0 gap-1.5">
              <label htmlFor="zonaprop-agency-code" className="text-sm text-secondary">Código de la inmobiliaria</label>
              <Input id="zonaprop-agency-code" name="agency_code" required defaultValue={agency_code ?? ""}
                autoCapitalize="none" spellCheck={false} aria-invalid={Boolean(mutation.errors.agency_code)}
                aria-describedby={mutation.errors.agency_code ? "zonaprop-code-help zonaprop-code-error" : "zonaprop-code-help"} />
              <p id="zonaprop-code-help" className="text-xs text-subtle">
                Lo elegís vos y identifica a la inmobiliaria ante Zonaprop. Letras, números y . _ @ -. Si lo cambiás, hay que volver a autorizar.
              </p>
              <FieldError id="zonaprop-code-error" error={mutation.errors.agency_code} />
            </div>
            <Field label="Nombre de contacto" error={mutation.errors.contact_name}>
              <Input name="contact_name" required autoComplete="name" defaultValue={account.contact_name ?? ""} />
            </Field>
            <Field label="Email de contacto" error={mutation.errors.contact_email}>
              <Input name="contact_email" type="email" required autoComplete="email" defaultValue={account.contact_email ?? ""} />
            </Field>
            <div className="grid min-w-0 gap-1.5">
              <label htmlFor="zonaprop-contact-phone" className="text-sm text-secondary">Teléfono de contacto</label>
              <Input id="zonaprop-contact-phone" name="contact_phone" type="tel" required autoComplete="tel"
                defaultValue={account.contact_phone ?? ""} aria-invalid={Boolean(mutation.errors.contact_phone)}
                aria-describedby={mutation.errors.contact_phone ? "zonaprop-phone-help zonaprop-phone-error" : "zonaprop-phone-help"} />
              <p id="zonaprop-phone-help" className="text-xs text-subtle">Se muestran en los avisos</p>
              <FieldError id="zonaprop-phone-error" error={mutation.errors.contact_phone} />
            </div>
            <Field label="Plan por defecto" error={mutation.errors.default_plan}>
              {enabled && plans ? (
                <Select className="min-w-0" value={plan} onChange={event => setPlan(event.target.value)}>
                  <option value="">Sin plan por defecto</option>
                  {plan && !plans.some(option => option.name === plan) && <option value={plan}>{plan}</option>}
                  {plans.map(option => <option key={option.name} value={option.name}>{option.name}</option>)}
                </Select>
              ) : <Input value={plan} onChange={event => setPlan(event.target.value)} />}
            </Field>
            <Button type="submit" className="min-h-11 sm:col-span-2 sm:justify-self-start">Guardar cuenta</Button>
          </fieldset>
        </form>
        {action === "save" && feedback}
        {optionsError && <LoadError message={optionsError} onRetry={() => {
          setOptionsError("");
          setOptionsAttempt(current => current + 1);
        }} />}
      </Card>

      <Card className={cardClass}>
        <h2 className="text-lg font-semibold">Asociación con Zonaprop</h2>
        <div className="flex flex-wrap items-center gap-2">
          <Badge className={associated ? "bg-forest-soft text-forest" : "bg-honey-soft text-honey"}>
            {associated ? "Autorizado" : "Falta autorizar"}
          </Badge>
          {associated && account.associated_at && (
            <time dateTime={account.associated_at} className="text-sm text-secondary">{formatDateTime(account.associated_at)}</time>
          )}
        </div>
        {configured && !associated && login_script_url && (
          <>
            <ol className="list-decimal space-y-1 pl-5 text-sm text-secondary">
              <li>Tocá el botón de Zonaprop e ingresá con un usuario administrador de la cuenta de la inmobiliaria en Zonaprop.</li>
              <li>Cuando termines, tocá Verificar.</li>
            </ol>
            <div id="opennavent" className="min-w-0 max-w-full [&_a]:inline-flex [&_a]:min-h-11 [&_a]:items-center [&_button]:min-h-11 [&_iframe]:max-w-full [&_img]:max-w-full" />
            <Script src={login_script_url} strategy="afterInteractive" key={login_script_url} />
            <Button type="button" variant="secondary" className="min-h-11 sm:justify-self-start"
              disabled={mutation.saving} onClick={verify}>Verificar</Button>
          </>
        )}
        {configured && !login_script_url && (
          <p className="text-sm text-secondary">Falta el código de integrador en el servidor (ZONAPROP_INTEGRATOR)</p>
        )}
        {account.last_error && <p role="alert" className="rounded-xl bg-danger-soft p-3 text-sm text-danger">{account.last_error}</p>}
        {action === "verify" && feedback}
      </Card>

      {associated && (
        <Card className={cardClass}>
          <h2 className="text-lg font-semibold">Avisos disponibles</h2>
          {plans?.length ? (
            <dl className="grid gap-2 text-sm">
              {plans.map(option => (
                <div key={option.name} className="flex flex-wrap items-baseline justify-between gap-x-3">
                  <dt>{option.name}</dt>
                  <dd className="text-secondary">{option.available ?? "sin dato"}</dd>
                </div>
              ))}
            </dl>
          ) : <p className="text-sm text-secondary">{!enabled || optionsError ? "Sin datos de planes." : plans ? "No hay planes disponibles." : "Cargando planes…"}</p>}
        </Card>
      )}

      <Card className={cardClass}>
        <h2 className="text-lg font-semibold">Consultas</h2>
        <p className="text-sm text-secondary">
          Última sincronización: {account.leads_synced_at ? formatDateTime(account.leads_synced_at) : "Todavía no se sincronizó"}
        </p>
        <Button type="button" variant="secondary" className="min-h-11 sm:justify-self-start"
          disabled={mutation.saving || !enabled || !associated} onClick={sync}>Traer consultas ahora</Button>
        {(!enabled || !associated) && <p className="text-sm text-subtle">Disponible cuando la cuenta esté autorizada.</p>}
        {action === "sync" && feedback}
      </Card>
    </div>
  );
}
