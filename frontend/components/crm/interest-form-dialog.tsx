"use client";

import { useState } from "react";
import { createInterest, updateInterest } from "@/lib/crm-api";
import { INTEREST_LEVEL_LABELS, type ClientRef, type Interest, type InterestLevel, type PropertyRef } from "@/types/crm";
import { CrmDialog, useCrmMutation, type DialogCallbacks } from "./crm-dialog";
import { Field, PairFields, Segments, textareaClass, type FixedPair } from "./form-fields";

export function InterestFormDialog({ interest, onClose, onChanged, ...fixed }: FixedPair & DialogCallbacks & {
  interest?: Interest;
}) {
  const [client, setClient] = useState<ClientRef | null>(null);
  const [property, setProperty] = useState<PropertyRef | null>(null);
  const [level, setLevel] = useState<InterestLevel>(interest?.level ?? "medio");
  const [notes, setNotes] = useState(interest?.notes ?? "");
  const { saving, message, errors, setErrors, clearErrors, run } = useCrmMutation();

  function submit() {
    const changes = { level, notes: notes.trim() || null };
    const clientId = interest?.client.id ?? fixed.clientId ?? client?.id;
    const propertyId = interest?.property.id ?? fixed.propertyId ?? property?.id;
    if (!clientId || !propertyId) {
      clearErrors();
      setErrors({
        client_id: clientId ? "" : "Elegí un cliente.",
        property_id: propertyId ? "" : "Elegí una propiedad."
      });
      return;
    }
    void run(() => interest ? updateInterest(interest.id, changes)
      : createInterest({ ...changes, client_id: clientId, property_id: propertyId }), () => {
      onChanged();
      onClose();
    });
  }

  return <CrmDialog title={interest ? "Editar interés" : "Agregar interés"} onClose={onClose}
    onSubmit={submit} saving={saving} message={message}>
    <PairFields clientId={interest?.client.id ?? fixed.clientId} propertyId={interest?.property.id ?? fixed.propertyId}
      clientName={interest?.client.name ?? fixed.clientName} propertyAddress={interest?.property.address ?? fixed.propertyAddress}
      client={client} property={property} onClientChange={setClient} onPropertyChange={setProperty} errors={errors} />
    <Segments label="Nivel de interés" options={INTEREST_LEVEL_LABELS} value={level} onChange={setLevel} error={errors.level} />
    <Field label="Notas" error={errors.notes}>
      <textarea className={textareaClass} rows={3} value={notes} onChange={event => setNotes(event.target.value)} />
    </Field>
  </CrmDialog>;
}
