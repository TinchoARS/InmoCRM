"use client";

import { useState } from "react";
import { useCurrentUser } from "@/components/current-user";
import { DeleteConfirmation } from "@/components/properties/delete-confirmation";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card } from "@/components/ui/card";
import { Select } from "@/components/ui/select";
import { deleteProposal, updateProposal } from "@/lib/crm-api";
import { PROPOSAL_STATUS_LABELS, type Proposal, type ProposalStatus } from "@/types/crm";
import { useCrmMutation } from "./crm-dialog";
import { formatMoney } from "./format";
import { Field } from "./form-fields";
import { ProposalFormDialog } from "./proposal-form-dialog";
import { RecordLinks, RecordNotes, type RecordVisibility } from "./record-details";

export function ProposalCard({ proposal, onChanged, ...visibility }: RecordVisibility & {
  proposal: Proposal;
  onChanged: () => void;
}) {
  const { isAdmin } = useCurrentUser();
  const [action, setAction] = useState<"edit" | "delete">();
  const [updated, setUpdated] = useState<{ base: Proposal; status: ProposalStatus }>();
  const { saving, message, errors, run, clearErrors } = useCrmMutation();
  const status = updated?.base === proposal ? updated.status : proposal.status;

  return <Card className="grid min-w-0 gap-3 p-3 sm:p-4">
    <div className="flex flex-wrap items-baseline justify-between gap-2">
      <p className="min-w-0 text-2xl font-semibold tabular-nums [overflow-wrap:anywhere]">{formatMoney(proposal.amount, proposal.currency)}</p>
      <Badge>{PROPOSAL_STATUS_LABELS[status]}</Badge>
    </div>
    <RecordLinks client={proposal.client} property={proposal.property} {...visibility} />
    <RecordNotes value={proposal.notes} />
    {(proposal.can_edit || isAdmin) && <div className="grid gap-2 border-t border-line pt-2 sm:flex sm:flex-wrap sm:items-end">
      {proposal.can_edit && <Field label="Cambiar estado" error={errors.status}>
          <Select value={status} className="min-w-0" disabled={saving}
            onChange={event => {
              const next = event.target.value as ProposalStatus;
              void run(async () => {
                const saved = await updateProposal(proposal.id, { status: next });
                setUpdated({ base: proposal, status: saved.status });
              }, onChanged);
            }}>
            {Object.entries(PROPOSAL_STATUS_LABELS).map(([value, label]) => <option key={value} value={value}>{label}</option>)}
          </Select>
        </Field>}
      <div className="flex flex-wrap gap-2">
        {proposal.can_edit && <Button type="button" variant="secondary" className="min-h-11" disabled={saving}
          onClick={() => { clearErrors(); setAction("edit"); }}>Editar</Button>}
        {isAdmin && <Button type="button" variant="ghost" className="min-h-11 text-danger" disabled={saving}
          onClick={() => { clearErrors(); setAction("delete"); }}>Eliminar</Button>}
      </div>
    </div>}
    {message && <p role="alert" className="break-words text-sm text-danger">{message}</p>}
    {proposal.can_edit && action === "edit" && <ProposalFormDialog proposal={status === proposal.status ? proposal : { ...proposal, status }}
      onChanged={onChanged} onClose={() => setAction(undefined)} />}
    {action === "delete" && isAdmin && <DeleteConfirmation title="Eliminar propuesta"
      description="¿Querés eliminar esta propuesta? Esta acción no se puede deshacer." onClose={() => setAction(undefined)}
      onConfirm={async () => { await deleteProposal(proposal.id); onChanged(); }} />}
  </Card>;
}
