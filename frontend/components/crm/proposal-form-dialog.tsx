"use client";

import { useEffect, useState } from "react";
import { Input } from "@/components/ui/input";
import { Select } from "@/components/ui/select";
import { createProposal, updateProposal } from "@/lib/crm-api";
import { fetchProperty } from "@/lib/properties-api";
import { PROPOSAL_STATUS_LABELS, type ClientRef, type PropertyRef, type Proposal, type ProposalStatus } from "@/types/crm";
import type { PropertyCurrency } from "@/types/property";
import { CrmDialog, useCrmMutation, type DialogCallbacks } from "./crm-dialog";
import { Field, PairFields, textareaClass, type FixedPair } from "./form-fields";
import { parseAmount } from "./format";

export function ProposalFormDialog({ proposal, propertyCurrency, onClose, onChanged, ...fixed }: FixedPair & DialogCallbacks & {
  proposal?: Proposal;
  propertyCurrency?: PropertyCurrency;
}) {
  const [client, setClient] = useState<ClientRef | null>(null);
  const [property, setProperty] = useState<PropertyRef | null>(null);
  const [fixedCurrency, setFixedCurrency] = useState<PropertyCurrency | "">("");
  const [currencyError, setCurrencyError] = useState("");
  const [currencyOverride, setCurrencyOverride] = useState<PropertyCurrency>();
  const currency = currencyOverride ?? proposal?.currency ?? property?.currency ?? propertyCurrency ?? fixedCurrency;
  const [amount, setAmount] = useState(() => proposal
    ? proposal.amount.toLocaleString("es-AR", { useGrouping: true, maximumFractionDigits: 2 }) : "");
  const [status, setStatus] = useState<ProposalStatus>(proposal?.status ?? "pendiente");
  const [notes, setNotes] = useState(proposal?.notes ?? "");
  const { saving, message, errors, setErrors, clearErrors, run } = useCrmMutation();
  const needsProperty = !proposal && !propertyCurrency && Boolean(fixed.propertyId);

  useEffect(() => {
    if (!needsProperty || !fixed.propertyId) return;
    let active = true;
    fetchProperty(fixed.propertyId).then(item => {
      if (active) setFixedCurrency(item.currency);
    }).catch(() => {
      if (active) setCurrencyError("No se pudo cargar la moneda de la propiedad. Elegila manualmente.");
    });
    return () => { active = false; };
  }, [needsProperty, fixed.propertyId]);

  function submit() {
    const clientId = proposal?.client.id ?? fixed.clientId ?? client?.id;
    const propertyId = proposal?.property.id ?? fixed.propertyId ?? property?.id;
    const parsed = parseAmount(amount);
    const validAmount = Number.isFinite(parsed) && parsed > 0;
    if (!clientId || !propertyId || !validAmount || !currency) {
      clearErrors();
      setErrors({
        client_id: clientId ? "" : "Elegí un cliente.",
        property_id: propertyId ? "" : "Elegí una propiedad.",
        amount: validAmount ? "" : "Ingresá un monto mayor a cero (ej. 120.000 o 1.500,50).",
        currency: currency ? "" : "Elegí una moneda."
      });
      return;
    }

    const changes = { amount: parsed, currency, notes: notes.trim() || null };
    void run(() => proposal ? updateProposal(proposal.id, { ...changes, status })
      : createProposal({ ...changes, client_id: clientId, property_id: propertyId }),
    () => { onChanged(); onClose(); });
  }

  return <CrmDialog title={proposal ? "Editar propuesta" : "Cargar propuesta"} onClose={onClose}
    onSubmit={submit} saving={saving} message={message}>
    <PairFields clientId={proposal?.client.id ?? fixed.clientId} propertyId={proposal?.property.id ?? fixed.propertyId}
      clientName={proposal?.client.name ?? fixed.clientName} propertyAddress={proposal?.property.address ?? fixed.propertyAddress}
      client={client} property={property} onClientChange={setClient} onPropertyChange={value => {
        setProperty(value);
        setCurrencyOverride(undefined);
      }} errors={errors} />
    <div className="grid grid-cols-[minmax(0,2fr)_minmax(0,1fr)] gap-2">
      <Field label="Monto" error={errors.amount}>
        <Input inputMode="decimal" value={amount} placeholder="Ej. 120.000" className="min-w-0 px-3 text-base"
          onChange={event => setAmount(event.target.value)} />
      </Field>
      <Field label="Moneda" error={errors.currency || (!currency ? currencyError : "")}>
        <Select value={currency} className="min-w-0 px-2 text-base"
          onChange={event => setCurrencyOverride(event.target.value as PropertyCurrency)}>
          <option value="" disabled>Elegí</option>
          <option value="USD">USD</option>
          <option value="ARS">ARS</option>
        </Select>
      </Field>
    </div>
    {proposal && <Field label="Estado" error={errors.status}>
      <Select value={status} className="min-w-0 text-base" onChange={event => setStatus(event.target.value as ProposalStatus)}>
        {Object.entries(PROPOSAL_STATUS_LABELS).map(([value, label]) => <option key={value} value={value}>{label}</option>)}
      </Select>
    </Field>}
    <Field label="Notas" error={errors.notes}>
      <textarea className={textareaClass} rows={3} value={notes} onChange={event => setNotes(event.target.value)} />
    </Field>
  </CrmDialog>;
}
