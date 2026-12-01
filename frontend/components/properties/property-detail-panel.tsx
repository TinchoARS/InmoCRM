"use client";

import { useEffect, useState } from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { ArrowLeft, Pencil, Trash2 } from "lucide-react";
import { RelationTabs } from "@/components/crm/relation-tabs";
import { useCurrentUser } from "@/components/current-user";
import { Button } from "@/components/ui/button";
import { Card } from "@/components/ui/card";
import { ApiError } from "@/lib/http";
import { deleteProperty, fetchProperty } from "@/lib/properties-api";
import {
  PROPERTY_OPERATION_LABELS, PROPERTY_TYPE_LABELS,
  type PropertyDetail, type PropertyImage
} from "@/types/property";
import { DeleteConfirmation } from "./delete-confirmation";
import { PropertyFormDialog } from "./property-form-dialog";
import { PropertyGallery } from "./property-gallery";
import { PropertyPortalsCard } from "./property-portals-card";
import { PropertyStatusBadge } from "./property-status-badge";

export function PropertyDetailPanel({ id }: { id: number }) {
  const router = useRouter();
  const { isAdmin } = useCurrentUser();
  const [property, setProperty] = useState<PropertyDetail | null>(null);
  const [error, setError] = useState("");
  const [attempt, setAttempt] = useState(0);
  const [editing, setEditing] = useState(false);
  const [deleting, setDeleting] = useState(false);
  const [galleryBusy, setGalleryBusy] = useState(false);

  useEffect(() => {
    let active = true;
    setError("");
    fetchProperty(id).then(data => {
      if (active) setProperty(data);
    }).catch(cause => {
      if (active) setError(cause instanceof ApiError ? cause.message : "No se pudo cargar la propiedad.");
    });
    return () => { active = false; };
  }, [id, attempt]);

  function updateImages(images: PropertyImage[]) {
    setProperty(current => current && ({ ...current, images, image_count: images.length, cover: images[0] ?? null }));
  }

  return (
    <>
      <Link href="/dashboard/propiedades" className="inline-flex min-h-11 items-center gap-2 text-sm text-secondary hover:text-ink">
        <ArrowLeft size={16} />Volver a propiedades
      </Link>
      {error ? <Card className="space-y-3 p-5">
        <p role="alert" className="text-danger">{error}</p>
        <Button variant="secondary" onClick={() => setAttempt(value => value + 1)}>Reintentar</Button>
      </Card> : !property ? <p role="status" className="text-subtle">Cargando propiedad…</p> : (
        <div className="min-w-0 space-y-6">
          <Card className="space-y-5 break-words p-5 sm:p-6">
            <div className="space-y-2">
              <h1 className="page-title text-xl [overflow-wrap:anywhere] sm:text-5xl">{property.address}</h1>
              <p className="text-subtle">{PROPERTY_TYPE_LABELS[property.property_type]} · {PROPERTY_OPERATION_LABELS[property.operation_type]} · {property.city}</p>
              <p className="text-sm text-subtle">{property.created_by ? `Cargada por ${property.created_by.name}` : "Cargada por: sin dato"}</p>
              <PropertyStatusBadge status={property.status} />
            </div>
            {property.owner_client && (
              <div className="flex flex-wrap items-center gap-x-3 text-sm [overflow-wrap:anywhere]">
                <Link href={`/dashboard/clientes/${property.owner_client.id}`}
                  className="inline-flex min-h-11 min-w-0 items-center underline underline-offset-4">
                  Propietario: {property.owner_client.name}
                </Link>
                {property.owner_client.phone && (
                  <a href={`tel:${property.owner_client.phone.trim().replace(/[^+\d]/g, "")}`}
                    className="inline-flex min-h-11 min-w-0 items-center text-secondary underline underline-offset-4">
                    {property.owner_client.phone}
                  </a>
                )}
              </div>
            )}
            <div className="flex flex-wrap gap-2">
              {property.can_edit && <Button disabled={galleryBusy} className="min-h-11 gap-2 disabled:opacity-45" onClick={() => setEditing(true)}><Pencil size={16} />Editar</Button>}
              {isAdmin && <Button variant="ghost" disabled={galleryBusy} className="min-h-11 gap-2 px-3 text-danger disabled:opacity-45" onClick={() => setDeleting(true)}><Trash2 size={16} />Eliminar propiedad</Button>}
            </div>
            <dl className="grid grid-cols-2 gap-3 sm:grid-cols-4">
              {[
                ["Precio", property.price === null ? "Sin precio" : `${property.currency} ${property.price.toLocaleString("es-AR")}`],
                ["Sup. total", property.area_m2 === null ? "Sin indicar" : `${property.area_m2.toLocaleString("es-AR")} m²`],
                ["Dormitorios", property.bedrooms ?? "Sin indicar"],
                ["Baños", property.bathrooms ?? "Sin indicar"],
                ["Sup. cubierta", property.covered_area_m2 == null ? null : `${property.covered_area_m2.toLocaleString("es-AR")} m²`],
                ["Ambientes", property.rooms],
                ["Cocheras", property.garages],
                ["Antigüedad", property.age_years == null ? null : property.age_years === 0 ? "A estrenar" : `${property.age_years} años`],
                ["Expensas", property.expenses == null ? null : `ARS ${property.expenses.toLocaleString("es-AR")}`]
              ].map(([label, value], index) => value != null && (
                <div key={label} className={`min-w-0 rounded-xl p-3 ${index === 0 ? "bg-brand-soft text-brand-strong" : "bg-field"}`}>
                  <dt className="text-xs font-medium">{label}</dt><dd className="mt-1 font-semibold [overflow-wrap:anywhere]">{value}</dd>
                </div>
              ))}
              {property.latitude != null && property.longitude != null && (
                <div className="min-w-0 rounded-xl bg-field px-3 pt-3">
                  <dt className="text-xs font-medium">Ubicación</dt>
                  <dd>
                    <a href={`https://www.google.com/maps?q=${property.latitude},${property.longitude}`}
                      target="_blank" rel="noopener noreferrer"
                      className="inline-flex min-h-11 items-center text-sm font-semibold underline underline-offset-4">
                      Ver en el mapa
                    </a>
                  </dd>
                </div>
              )}
            </dl>
            {property.description && <p className="whitespace-pre-line text-sm leading-6 text-secondary">{property.description}</p>}
          </Card>
          <PropertyGallery id={id} canEdit={property.can_edit} address={property.address} images={property.images} onImages={updateImages} busy={galleryBusy} onBusy={setGalleryBusy} />
          {/* Cambiar datos o fotos deja el aviso desactualizado: la tarjeta se vuelve a pedir. */}
          <PropertyPortalsCard propertyId={property.id}
            coordinates={property.latitude != null && property.longitude != null ? { latitude: property.latitude, longitude: property.longitude } : null}
            refreshKey={`${property.updated_at}|${property.images.map(image => image.id).join(",")}`} />
          <RelationTabs key={property.id} propertyId={property.id} propertyAddress={property.address} propertyCurrency={property.currency} />
          {property.can_edit && editing && <PropertyFormDialog property={property} onClose={() => setEditing(false)} onSaved={saved => {
            setProperty(saved);
            setEditing(false);
          }} />}
          {isAdmin && deleting && <DeleteConfirmation title="¿Eliminar la propiedad?" description={`Se eliminará «${property.address}» junto con todas sus fotos, sus interesados, visitas y propuestas (el historial queda). Esta acción es definitiva.`}
            onClose={() => setDeleting(false)} onConfirm={async () => {
              await deleteProperty(id);
              router.replace("/dashboard/propiedades");
            }} />}
        </div>
      )}
    </>
  );
}
