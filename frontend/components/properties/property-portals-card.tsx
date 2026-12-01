"use client";

import { useEffect, useId, useRef, useState } from "react";
import { formatDateTime } from "@/components/crm/format";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card } from "@/components/ui/card";
import { ApiError } from "@/lib/http";
import { fetchPropertyPortals, publishToZonaprop, refreshZonapropStatus, unpublishFromZonaprop } from "@/lib/portals-api";
import { PUBLICATION_STATUS_LABELS, type PortalMessage, type PropertyPortalStatus, type PublicationStatus } from "@/types/portal";
import { PortalPublishDialog } from "./portal-publish-dialog";
import { PropertyDialog } from "./property-dialog";

type PropertyPortalsCardProps = {
  propertyId: number;
  coordinates: { latitude: number; longitude: number } | null;
  refreshKey: string;
};

type PortalAction = "update" | "refresh" | "unpublish";
type PortalDialog = { type: "publish"; portal: PropertyPortalStatus } | { type: "unpublish" };

const statusColors: Record<PublicationStatus, string> = {
  online: "bg-success-soft text-success",
  offline: "bg-muted text-copy",
  procesando: "bg-honey-soft text-honey",
  error: "bg-danger-soft text-danger"
};

const messageColors: Record<PortalMessage["type"], string> = {
  error: "text-danger",
  warning: "text-honey",
  info: "text-subtle"
};

function UnpublishConfirmation({ pending, error, onClose, onConfirm }: {
  pending: boolean;
  error: string;
  onClose: () => void;
  onConfirm: () => void;
}) {
  const titleId = useId();

  return (
    <PropertyDialog titleId={titleId} className="w-[calc(100%-2rem)] max-w-sm rounded-3xl border border-line"
      onClose={() => { if (!pending) onClose(); }}>
      <div className="space-y-4 p-5 [overflow-wrap:anywhere]">
        <h2 id={titleId} className="text-xl font-semibold">¿Despublicar de Zonaprop?</h2>
        <p className="text-sm text-secondary">El aviso deja de verse en el portal. Lo podés volver a publicar después.</p>
        {error && <p role="alert" className="text-sm text-danger">{error}</p>}
        <div className="flex flex-col gap-2 sm:flex-row sm:justify-end">
          <Button type="button" variant="secondary" disabled={pending} onClick={onClose}>Cancelar</Button>
          <Button type="button" className="bg-danger text-white enabled:hover:bg-danger/90" disabled={pending} onClick={onConfirm}>
            {pending ? "Despublicando…" : "Despublicar"}
          </Button>
        </div>
      </div>
    </PropertyDialog>
  );
}

function PropertyPortalsContent({ propertyId, coordinates, refreshKey }: PropertyPortalsCardProps) {
  const [portals, setPortals] = useState<PropertyPortalStatus[] | null>(null);
  const [loading, setLoading] = useState(true);
  const [loadError, setLoadError] = useState("");
  const [retryCount, setRetryCount] = useState(0);
  const [dialog, setDialog] = useState<PortalDialog | null>(null);
  const [action, setAction] = useState<PortalAction | null>(null);
  const [actionError, setActionError] = useState("");
  const actionInFlight = useRef(false);
  const mutationVersion = useRef(0);

  useEffect(() => {
    let active = true;
    const version = mutationVersion.current;
    setLoading(true);
    setLoadError("");
    fetchPropertyPortals(propertyId).then(result => {
      if (active && version === mutationVersion.current) setPortals(result);
    }).catch(cause => {
      if (active && version === mutationVersion.current) {
        setLoadError(cause instanceof ApiError ? cause.message : "No se pudo cargar el estado en los portales.");
      }
    }).finally(() => {
      if (active) setLoading(false);
    });
    return () => { active = false; };
  }, [propertyId, refreshKey, retryCount]);

  function reloadStatus() {
    setRetryCount(count => count + 1);
  }

  function applyPortalStatus(updated: PropertyPortalStatus) {
    // Una consulta que empezó antes de la mutación no debe pisar su resultado.
    mutationVersion.current++;
    setLoadError("");
    setPortals(current => current?.map(portal => portal.portal === updated.portal ? updated : portal) ?? [updated]);
  }

  async function runAction(nextAction: PortalAction) {
    if (actionInFlight.current) return;
    actionInFlight.current = true;
    setAction(nextAction);
    setActionError("");
    try {
      const updated = await {
        update: () => publishToZonaprop(propertyId, {}),
        refresh: () => refreshZonapropStatus(propertyId),
        unpublish: () => unpublishFromZonaprop(propertyId)
      }[nextAction]();
      applyPortalStatus(updated);
      if (nextAction === "unpublish") setDialog(null);
    } catch (cause) {
      setActionError(cause instanceof ApiError ? cause.message : "No se pudo completar la operación. Intentá de nuevo.");
      if (nextAction === "update" && cause instanceof ApiError && cause.status === 502) reloadStatus();
    } finally {
      actionInFlight.current = false;
      setAction(null);
    }
  }

  const disabled = loading || Boolean(loadError) || action !== null || dialog !== null;

  return (
    <Card className="min-w-0 space-y-4 p-5 [overflow-wrap:anywhere] sm:p-6">
      <h2 className="text-lg font-semibold">Portales</h2>
      {loading && <p role="status" className="text-sm text-subtle">Cargando portales…</p>}
      {loadError && (
        <div className="space-y-2">
          <p role="alert" className="text-sm text-danger">{loadError}</p>
          <Button type="button" variant="secondary" disabled={action !== null || dialog !== null} onClick={reloadStatus}>Reintentar</Button>
        </div>
      )}
      {portals?.map(portal => {
        const { publication, enabled, can_manage: canManage, problems, warnings } = portal;
        const active = publication?.status === "online" || publication?.status === "procesando";
        return (
          <section key={portal.portal} className="min-w-0 space-y-3 border-t border-line pt-3">
            <div className="flex flex-wrap items-center gap-2">
              <h3 className="font-semibold">{portal.name}</h3>
              {enabled && publication && <Badge className={statusColors[publication.status]}>{PUBLICATION_STATUS_LABELS[publication.status]}</Badge>}
            </div>
            {!enabled ? (
              <p className="text-sm text-subtle">{problems[0]}</p>
            ) : (
              <>
                {publication && (publication.portal_listing_id || publication.published_at) && (
                  <div className="flex flex-wrap gap-x-3 gap-y-1 text-sm text-subtle">
                    {publication.portal_listing_id && <p>Aviso N° {publication.portal_listing_id}</p>}
                    {publication.published_at && <p>Fecha de publicación <time dateTime={publication.published_at}>
                      {formatDateTime(publication.published_at)}
                    </time></p>}
                  </div>
                )}
                {publication?.outdated && (
                  <p className="rounded-xl bg-honey-soft p-3 text-sm text-honey">La propiedad cambió y el aviso todavía no se actualizó</p>
                )}
                {problems.length > 0 && (
                  <ul className="list-disc space-y-1 rounded-xl bg-danger-soft py-3 pr-3 pl-7 text-sm text-danger">
                    {problems.map((problem, index) => <li key={index}>{problem}</li>)}
                  </ul>
                )}
                {warnings.length > 0 && (
                  <ul className="list-disc space-y-1 pl-5 text-sm text-subtle">
                    {warnings.map((warning, index) => <li key={index}>{warning}</li>)}
                  </ul>
                )}
                {publication?.last_error && !publication.messages.some(({ text }) => text === publication.last_error) && (
                  <p className="text-sm text-danger">{publication.last_error}</p>
                )}
                {publication && publication.messages.length > 0 && (
                  <ul className="space-y-1 text-sm">
                    {publication.messages.map(({ type, text, code }, index) => (
                      <li key={index} className={messageColors[type]}>
                        {text}{code && <> <span className="text-xs">({code})</span></>}
                      </li>
                    ))}
                  </ul>
                )}
                {canManage && (
                  <div className="flex flex-col gap-2 sm:flex-row sm:flex-wrap">
                    {!active && (
                      <Button type="button" disabled={disabled || problems.length > 0} onClick={() => {
                        setActionError("");
                        setDialog({ type: "publish", portal });
                      }}>{publication ? "Publicar de nuevo" : "Publicar en Zonaprop"}</Button>
                    )}
                    {active && (
                      <Button type="button" disabled={disabled} onClick={() => void runAction("update")}>
                        {action === "update" ? "Actualizando aviso…" : "Actualizar aviso"}
                      </Button>
                    )}
                    {active && (
                      <>
                        <Button type="button" variant="secondary" disabled={disabled} onClick={() => void runAction("refresh")}>
                          {action === "refresh" ? "Consultando estado…" : "Consultar estado"}
                        </Button>
                        <Button type="button" variant="ghost" className="text-danger" disabled={disabled} onClick={() => {
                          setActionError("");
                          setDialog({ type: "unpublish" });
                        }}>{action === "unpublish" ? "Despublicando…" : "Despublicar"}</Button>
                      </>
                    )}
                  </div>
                )}
              </>
            )}
          </section>
        );
      })}
      {actionError && dialog?.type !== "unpublish" && (
        <p role="alert" className="rounded-xl bg-danger-soft p-3 text-sm text-danger">{actionError}</p>
      )}
      {dialog?.type === "publish" && (
        <PortalPublishDialog propertyId={propertyId} portal={dialog.portal} coordinates={coordinates}
          onPublished={updated => {
            applyPortalStatus(updated);
            setDialog(null);
          }}
          onClose={reload => {
            setDialog(null);
            if (reload) reloadStatus();
          }} />
      )}
      {dialog?.type === "unpublish" && (
        <UnpublishConfirmation pending={action === "unpublish"} error={actionError} onConfirm={() => void runAction("unpublish")}
          onClose={() => {
            setActionError("");
            setDialog(null);
          }} />
      )}
    </Card>
  );
}

export function PropertyPortalsCard({ propertyId, coordinates, refreshKey }: {
  propertyId: number;
  coordinates: { latitude: number; longitude: number } | null;
  refreshKey: string;
}) {
  return <PropertyPortalsContent key={propertyId} propertyId={propertyId} coordinates={coordinates} refreshKey={refreshKey} />;
}
