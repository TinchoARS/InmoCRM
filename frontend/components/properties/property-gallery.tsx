"use client";

import { useState } from "react";
import { ArrowLeft, ArrowRight, Expand, Images, Star, Trash2 } from "lucide-react";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card } from "@/components/ui/card";
import { ApiError } from "@/lib/http";
import { deletePropertyImage, fetchProperty, reorderPropertyImages, setPropertyCover } from "@/lib/properties-api";
import { PROPERTY_IMAGE_LIMITS, type PropertyImage } from "@/types/property";
import { DeleteConfirmation } from "./delete-confirmation";
import { PropertyImageUpload } from "./property-image-upload";
import { PropertyImageViewer } from "./property-image-viewer";
import { PropertyThumbnail } from "./property-thumbnail";

export function PropertyGallery({ id, address, images, canEdit, busy, onBusy, onImages }: {
  id: number;
  address: string;
  images: PropertyImage[];
  canEdit: boolean;
  busy: boolean;
  onBusy: (busy: boolean) => void;
  onImages: (images: PropertyImage[]) => void;
}) {
  const [viewer, setViewer] = useState<number | null>(null);
  const [deleting, setDeleting] = useState<PropertyImage | null>(null);
  const [error, setError] = useState("");
  const [needsReload, setNeedsReload] = useState(false);
  const [notice, setNotice] = useState("");
  const locked = busy || needsReload;

  async function reconcile() {
    try {
      onImages((await fetchProperty(id)).images);
      setNeedsReload(false);
    } catch {
      setNeedsReload(true);
    }
  }

  async function changeOrder(action: () => Promise<PropertyImage[]>, success: string) {
    if (!canEdit || locked) return;
    onBusy(true);
    setNotice("Guardando cambios…");
    setError("");
    try {
      onImages(await action());
      setNotice(success);
    } catch (cause) {
      setError(cause instanceof ApiError ? cause.message : "No se pudo actualizar la galería.");
      setNotice("");
      await reconcile();
    } finally {
      onBusy(false);
    }
  }

  function move(index: number, offset: number) {
    const ids = images.map(image => image.id);
    const target = index + offset;
    [ids[index], ids[target]] = [ids[target], ids[index]];
    void changeOrder(() => reorderPropertyImages(id, ids), "Orden guardado.");
  }

  return (
    <Card className="min-w-0 space-y-5 p-4 sm:p-6">
      <header className="flex flex-wrap items-baseline justify-between gap-2">
        <h2 className="text-2xl font-semibold">Galería</h2>
        <span className="text-sm text-subtle">{images.length} de {PROPERTY_IMAGE_LIMITS.maxPerProperty} fotos</span>
      </header>
      {canEdit && <PropertyImageUpload id={id} count={images.length} busy={locked} onBusy={onBusy} onImages={onImages} onReconcile={reconcile} />}
      {canEdit && needsReload && <div className="space-y-2">
        <p role="alert" className="text-sm text-danger">No pudimos verificar qué fotos quedaron guardadas. Actualizá la galería para continuar.</p>
        <Button variant="secondary" disabled={busy} onClick={async () => {
          onBusy(true);
          await reconcile();
          onBusy(false);
        }}>Actualizar galería</Button>
      </div>}
      {error && <p role="alert" className="text-sm text-danger">{error}</p>}
      {notice && <p role="status" className="text-sm text-secondary">{notice}</p>}
      {images.length === 0 ? (
        <div className="flex items-center gap-3 border-t border-line pt-5 text-sm text-subtle">
          <Images className="shrink-0" size={22} />{canEdit ? "La primera foto que subas va a ser la portada." : "Todavía no hay fotos."}
        </div>
      ) : (
        <ol className="grid grid-cols-2 gap-2 sm:gap-4 xl:grid-cols-3">
          {images.map((image, index) => (
            <li key={image.id} className={`min-w-0 overflow-hidden rounded-2xl border bg-field ${index === 0 ? "border-brand/50" : "border-line"}`}>
              <button type="button" disabled={busy} aria-label={`Ampliar foto ${index + 1} de ${address}`} onClick={() => setViewer(index)}
                className="relative block aspect-[16/10] min-h-11 w-full bg-muted focus-visible:outline-offset-[-3px]">
                <PropertyThumbnail key={image.id} src={image.urls.thumb} srcSet={`${image.urls.thumb} 480w, ${image.urls.large} 1600w`}
                  sizes="(min-width: 1280px) 30vw, 50vw" alt={`${address}, foto ${index + 1}`} />
                {index === 0 && <Badge className="absolute left-2 top-2 gap-1 border-0 bg-honey-soft text-honey"><Star size={12} />Portada</Badge>}
                <Expand size={28} className="absolute right-2 top-2 rounded-lg bg-black/70 p-1.5 text-white" />
              </button>
              <div className="space-y-1 p-2">
                <span className="block pl-1 text-sm text-secondary">Foto {index + 1}</span>
                {canEdit && <div className="grid grid-cols-2 gap-1 sm:flex sm:flex-wrap">
                  <Button variant="secondary" className="min-h-11 min-w-11 p-0 disabled:opacity-35" aria-label={`Mover foto ${index + 1} antes`} title="Mover antes"
                    disabled={locked || index === 0} onClick={() => move(index, -1)}><ArrowLeft size={17} /></Button>
                  <Button variant="secondary" className="min-h-11 min-w-11 p-0 disabled:opacity-35" aria-label={`Mover foto ${index + 1} después`} title="Mover después"
                    disabled={locked || index === images.length - 1} onClick={() => move(index, 1)}><ArrowRight size={17} /></Button>
                  {index > 0 && <Button variant="ghost" className="min-h-11 min-w-11 p-0" disabled={locked}
                    aria-label={`Usar foto ${index + 1} como portada`} title="Usar como portada"
                    onClick={() => void changeOrder(() => setPropertyCover(id, image.id), "Portada actualizada.")}>
                    <Star size={17} />
                  </Button>}
                  <Button variant="ghost" disabled={locked} aria-label={`Borrar foto ${index + 1}`} title="Borrar foto"
                    className="col-start-2 min-h-11 min-w-11 p-0 text-danger sm:ml-auto"
                    onClick={() => setDeleting(image)}><Trash2 size={17} /></Button>
                </div>}
              </div>
            </li>
          ))}
        </ol>
      )}
      {viewer !== null && images[viewer] && <PropertyImageViewer images={images} initialIndex={viewer} address={address} onClose={() => setViewer(null)} />}
      {canEdit && deleting && <DeleteConfirmation title="¿Borrar esta foto?"
        description={deleting.position === 0 && images.length > 1 ? "La siguiente foto va a quedar como portada. Esta acción es definitiva." : "La foto se eliminará de la propiedad. Esta acción es definitiva."}
        onClose={() => setDeleting(null)} onConfirm={async () => {
          setError("");
          setNotice("");
          onBusy(true);
          try {
            try {
              await deletePropertyImage(id, deleting.id);
            } catch (cause) {
              if (!(cause instanceof ApiError && cause.status === 404)) throw cause;
            }
            onImages(images.filter(image => image.id !== deleting.id).map((image, position) => ({ ...image, position })));
            await reconcile();
            setNotice("Foto eliminada.");
          } finally {
            onBusy(false);
          }
        }} />}
    </Card>
  );
}
