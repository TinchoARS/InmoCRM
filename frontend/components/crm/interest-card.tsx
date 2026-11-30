"use client";

import { useState } from "react";
import { DeleteConfirmation } from "@/components/properties/delete-confirmation";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card } from "@/components/ui/card";
import { deleteInterest } from "@/lib/crm-api";
import { INTEREST_LEVEL_LABELS, type Interest } from "@/types/crm";
import { InterestFormDialog } from "./interest-form-dialog";
import { ProposalFormDialog } from "./proposal-form-dialog";
import { RecordLinks, RecordNotes, type RecordVisibility } from "./record-details";
import { VisitFormDialog } from "./visit-form-dialog";

export function InterestCard({ interest, onChanged, ...visibility }: RecordVisibility & {
  interest: Interest;
  onChanged: () => void;
}) {
  const [action, setAction] = useState<"visit" | "proposal" | "edit" | "delete">();
  const { client, property } = interest;
  const fixed = {
    clientId: client.id, clientName: client.name, propertyId: property.id, propertyAddress: property.address
  };
  const close = () => setAction(undefined);

  return <Card className="grid min-w-0 gap-3 p-3 sm:p-4">
    <div><Badge className={interest.level === "alto" ? "bg-honey-soft text-honey" : ""}>
      Nivel {INTEREST_LEVEL_LABELS[interest.level].toLowerCase()}
    </Badge></div>
    <RecordLinks client={client} property={property} {...visibility} />
    <RecordNotes value={interest.notes} />
    <div className="flex flex-wrap gap-2 border-t border-line pt-2">
      <Button type="button" variant="secondary" className="min-h-11 px-3" onClick={() => setAction("visit")}>Agendar visita</Button>
      <Button type="button" variant="secondary" className="min-h-11 px-3" onClick={() => setAction("proposal")}>Propuesta</Button>
      <Button type="button" variant="ghost" className="min-h-11 px-3" onClick={() => setAction("edit")}>Editar</Button>
      {interest.can_delete && <Button type="button" variant="ghost" className="min-h-11 px-3 text-danger" onClick={() => setAction("delete")}>Quitar</Button>}
    </div>
    {action === "visit" && <VisitFormDialog {...fixed} onClose={close} onChanged={onChanged} />}
    {action === "proposal" && <ProposalFormDialog {...fixed} propertyCurrency={property.currency} onClose={close} onChanged={onChanged} />}
    {action === "edit" && <InterestFormDialog interest={interest} onClose={close} onChanged={onChanged} />}
    {interest.can_delete && action === "delete" && <DeleteConfirmation title="Quitar interés"
      description="¿Querés quitar el interés de este cliente por la propiedad?" onClose={close}
      onConfirm={async () => { await deleteInterest(interest.id); onChanged(); }} />}
  </Card>;
}
