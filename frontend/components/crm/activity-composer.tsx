"use client";

import { useState, type FormEvent } from "react";
import { Button } from "@/components/ui/button";
import { createActivity } from "@/lib/crm-api";
import { MANUAL_ACTIVITY_LABELS, type ManualActivityKind } from "@/types/crm";
import { CrmDialog, useCrmMutation } from "./crm-dialog";
import { Field, FieldError, Segments, textareaClass } from "./form-fields";

export function ActivityComposer({ clientId, propertyId, onChanged, onClose }: (
  { clientId: number; propertyId?: number } | { clientId?: number; propertyId: number }
) & {
  onChanged: () => void;
  onClose?: () => void;
}) {
  const [kind, setKind] = useState<ManualActivityKind>("nota");
  const [description, setDescription] = useState("");
  const { saving, message, errors, setErrors, clearErrors, run } = useCrmMutation();

  function submit() {
    const text = description.trim();
    if (!text) {
      clearErrors();
      setErrors({ description: "Escribí la actividad." });
      return;
    }
    void run(() => createActivity({ kind, description: text, client_id: clientId, property_id: propertyId }), () => {
      setKind("nota");
      setDescription("");
      onChanged();
      onClose?.();
    });
  }

  const fields = <>
    <Segments label="Tipo de actividad" options={MANUAL_ACTIVITY_LABELS} value={kind} onChange={setKind} error={errors.kind} />
    <Field label="Descripción" error={errors.description}>
      <textarea className={textareaClass} rows={4} value={description} onChange={event => setDescription(event.target.value)} />
    </Field>
    <FieldError error={errors.client_id || errors.property_id} />
  </>;

  if (onClose) {
    return <CrmDialog title="Registrar actividad" saving={saving} message={message} onClose={onClose} onSubmit={submit}>
      {fields}
    </CrmDialog>;
  }

  function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    submit();
  }

  return <form onSubmit={handleSubmit} className="rounded-3xl border border-white/10 bg-white/5 p-3">
    <fieldset className="min-w-0 space-y-3" disabled={saving}>
      {fields}
      {message && <p role="alert" className="break-words text-sm text-red-300">{message}</p>}
      <Button type="submit" className="min-h-11 disabled:opacity-60">{saving ? "Guardando…" : "Guardar"}</Button>
    </fieldset>
  </form>;
}
