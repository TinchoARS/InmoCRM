"use client";

import { useState } from "react";
import { CrmDialog, useCrmMutation } from "@/components/crm/crm-dialog";
import { Field } from "@/components/crm/form-fields";
import { LoadError } from "@/components/crm/paged-list";
import { Select } from "@/components/ui/select";
import { useUserOptions } from "@/components/users/use-user-options";
import { reassignClientOwner } from "@/lib/clients-api";
import type { Client } from "@/types/client";

export function ClientOwnerDialog({ client, onClose, onSaved }: {
  client: Client;
  onClose: () => void;
  onSaved: (client: Client) => void;
}) {
  const { users, error, retry } = useUserOptions();
  const [ownerId, setOwnerId] = useState("");
  const mutation = useCrmMutation();
  const options = users?.filter(user => user.id !== client.owner?.id);

  function submit() {
    void mutation.run(async () => {
      onSaved(await reassignClientOwner(client.id, Number(ownerId)));
    }, onClose);
  }

  return <CrmDialog title="Cambiar dueño" onClose={onClose} onSubmit={submit}
    saving={mutation.saving} message={mutation.errors.owner_id ? undefined : mutation.message}
    submitLabel="Cambiar dueño" submitDisabled={!ownerId}>
    {error ? <LoadError message={error} onRetry={retry} />
      : !options ? <p role="status" className="text-sm text-secondary">Cargando usuarios…</p>
      : options.length === 0 ? <p role="status" className="text-sm text-secondary">No hay otros usuarios activos.</p>
      : <Field label="Nuevo dueño" error={mutation.errors.owner_id}>
        <Select className="min-w-0" required value={ownerId} onChange={event => {
          setOwnerId(event.target.value);
          mutation.clearErrors();
        }}>
          <option value="">Elegí un usuario</option>
          {options.map(user => <option key={user.id} value={user.id}>{user.name}</option>)}
        </Select>
      </Field>}
  </CrmDialog>;
}
