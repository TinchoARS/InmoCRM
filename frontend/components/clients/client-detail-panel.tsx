"use client";

import Link from "next/link";
import { useEffect, useState } from "react";
import { ArrowLeft, Mail, MessageCircle, Pencil, Phone, Share2, UserCog } from "lucide-react";
import { RelationTabs } from "@/components/crm/relation-tabs";
import { useCurrentUser } from "@/components/current-user";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card } from "@/components/ui/card";
import { fetchClient, updateClient, updateClientShares } from "@/lib/clients-api";
import { ApiError } from "@/lib/http";
import { CLIENT_SOURCE_LABELS, CLIENT_STATUS_LABELS, CLIENT_TYPE_LABELS, canManageClient, clientFullName, type Client } from "@/types/client";
import { PROPERTY_OPERATION_LABELS, PROPERTY_STATUS_LABELS } from "@/types/property";
import { ClientFormDialog } from "./client-form-dialog";
import { ClientOwnerDialog } from "./client-owner-dialog";
import { ClientShareDialog } from "./client-share-dialog";

export function ClientDetailPanel({ id }: { id: number }) {
  const [client, setClient] = useState<Client>();
  const [clientError, setClientError] = useState("");
  const [clientAttempt, setClientAttempt] = useState(0);

  useEffect(() => {
    let active = true;
    fetchClient(id).then(data => {
      if (active) setClient(data);
    }).catch(cause => {
      if (active) setClientError(cause instanceof ApiError ? cause.message : "No se pudo cargar el cliente.");
    });
    return () => { active = false; };
  }, [id, clientAttempt]);

  return <div className="grid min-w-0 gap-4">
    <Link href="/dashboard/clientes" className="inline-flex min-h-11 items-center gap-2 justify-self-start rounded-xl text-sm text-secondary hover:text-ink">
      <ArrowLeft size={16} aria-hidden="true" /> Volver a clientes
    </Link>
    {clientError ? <Card className="grid gap-2 p-4">
      <p role="alert" className="break-words text-danger">{clientError}</p>
      <Button type="button" variant="secondary" className="min-h-11 justify-self-start" onClick={() => {
        setClientError("");
        setClientAttempt(value => value + 1);
      }}>Reintentar</Button>
    </Card> : client ? <ClientCrm client={client} onClientChanged={setClient} />
      : <p role="status" className="text-secondary">Cargando cliente…</p>}
  </div>;
}

function ClientCrm({ client, onClientChanged }: { client: Client; onClientChanged: (client: Client) => void }) {
  const currentUser = useCurrentUser();
  const [editing, setEditing] = useState(false);
  const [sharing, setSharing] = useState(false);
  const [reassigning, setReassigning] = useState(false);
  const [refreshKey, setRefreshKey] = useState(0);
  const name = clientFullName(client);
  const canManage = canManageClient(client, currentUser);

  function refresh(updated: Client) {
    onClientChanged(updated);
    setRefreshKey(value => value + 1);
  }

  return <>
    <RelationTabs key={client.id} clientId={client.id} clientName={name} refreshKey={refreshKey}
      header={<>
        <ClientHeader client={client} name={name} onEdit={() => setEditing(true)}
          onShare={canManage ? () => setSharing(true) : undefined}
          onChangeOwner={currentUser.isAdmin ? () => setReassigning(true) : undefined} />
        {client.client_type === "propietario" && <ClientProperties client={client} />}
      </>} />
    {editing && <ClientFormDialog client={client} onClose={() => setEditing(false)} onSubmit={async data => {
      refresh(await updateClient(client.id, data));
    }} />}
    {sharing && canManage && <ClientShareDialog client={client} onClose={() => setSharing(false)} onSave={async ids => {
      refresh(await updateClientShares(client.id, ids));
    }} />}
    {reassigning && currentUser.isAdmin && <ClientOwnerDialog client={client}
      onClose={() => setReassigning(false)} onSaved={refresh} />}
  </>;
}

function ClientHeader({ client, name, onEdit, onShare, onChangeOwner }: {
  client: Client;
  name: string;
  onEdit: () => void;
  onShare?: () => void;
  onChangeOwner?: () => void;
}) {
  const digits = client.phone.replace(/\D/g, "");
  const international = client.phone.trim().startsWith("+");
  const contactClass = "inline-flex min-h-11 min-w-0 items-center gap-2 rounded-xl border border-line px-3 text-sm hover:bg-hover";
  return <Card className="grid min-w-0 gap-3 p-3 sm:p-5">
    <div className="flex flex-wrap items-start justify-between gap-2">
      <div className="grid min-w-0 gap-2">
        <h1 className="page-title text-xl [overflow-wrap:anywhere] sm:text-5xl">{name}</h1>
        <div className="flex flex-wrap items-center gap-2">
          <Badge>{CLIENT_STATUS_LABELS[client.status]}</Badge>
          <p className="text-sm text-secondary">{CLIENT_TYPE_LABELS[client.client_type]} · Origen {CLIENT_SOURCE_LABELS[client.source]}</p>
        </div>
        <p className="text-sm text-secondary [overflow-wrap:anywhere]">
          {client.owner ? `Dueño: ${client.owner.name}` : "Sin dueño asignado"}
        </p>
        <p className="text-sm text-secondary [overflow-wrap:anywhere]">
          {client.shared_with.length > 0
            ? `Compartido con ${client.shared_with.map(user => user.name).join(", ")}`
            : "Sin compartir"}
        </p>
      </div>
      <div className="flex flex-wrap gap-2">
        <Button type="button" variant="secondary" className="min-h-11 gap-2 px-3" onClick={onEdit}>
          <Pencil size={16} aria-hidden="true" /> Editar
        </Button>
        {onShare && <Button type="button" variant="secondary" className="min-h-11 gap-2 px-3" onClick={onShare}>
          <Share2 size={16} aria-hidden="true" /> Compartir
        </Button>}
        {onChangeOwner && <Button type="button" variant="secondary" className="min-h-11 gap-2 px-3" onClick={onChangeOwner}>
          <UserCog size={16} aria-hidden="true" /> Cambiar dueño
        </Button>}
      </div>
    </div>
    <div className="grid gap-1">
      <p className="text-sm text-secondary [overflow-wrap:anywhere]">{client.phone || "Sin teléfono"}</p>
      <div className="flex flex-wrap gap-2">
        {digits && <a href={`tel:${international ? "+" : ""}${digits}`} className={contactClass}>
          <Phone size={16} className="shrink-0" aria-hidden="true" /> Llamar
        </a>}
        {digits && international && <a href={`https://wa.me/${digits}`} target="_blank" rel="noopener noreferrer"
          className={`${contactClass} text-success`}>
          <MessageCircle size={16} className="shrink-0" aria-hidden="true" /> WhatsApp
        </a>}
        {client.email && <a href={`mailto:${client.email}`} className={contactClass}>
          <Mail size={16} className="shrink-0" aria-hidden="true" />
          <span className="[overflow-wrap:anywhere]">{client.email}</span>
        </a>}
      </div>
    </div>
    {client.notes && <div className="border-t border-line pt-3 text-sm">
      <p className="font-medium">Notas</p>
      <p className="whitespace-pre-wrap text-secondary [overflow-wrap:anywhere]">{client.notes}</p>
    </div>}
  </Card>;
}

function ClientProperties({ client }: { client: Client }) {
  return (
    <Card className="grid min-w-0 gap-2 p-3 sm:p-5">
      <h2 className="text-lg font-semibold">Propiedades</h2>
      {client.owned_properties.length === 0 ? <p className="text-sm text-secondary">Sin propiedades vinculadas.</p> : (
        <ul className="divide-y divide-line">
          {client.owned_properties.map(property => (
            <li key={property.id}>
              <Link href={`/dashboard/propiedades/${property.id}`}
                className="flex min-h-11 flex-wrap items-center justify-between gap-x-3 gap-y-1 rounded-lg px-2 py-2 hover:bg-hover">
                <span className="min-w-0 [overflow-wrap:anywhere]">{property.address}</span>
                <span className="text-sm text-secondary">
                  {PROPERTY_OPERATION_LABELS[property.operation_type]} · {PROPERTY_STATUS_LABELS[property.status]}
                </span>
              </Link>
            </li>
          ))}
        </ul>
      )}
    </Card>
  );
}
