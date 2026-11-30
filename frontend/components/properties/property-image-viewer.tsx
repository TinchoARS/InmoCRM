"use client";

import { useRef, useState } from "react";
import { ChevronLeft, ChevronRight, ExternalLink, X } from "lucide-react";
import { Button } from "@/components/ui/button";
import type { PropertyImage } from "@/types/property";
import { PropertyDialog } from "./property-dialog";

export function PropertyImageViewer({ images, initialIndex, address, onClose }: {
  images: PropertyImage[];
  initialIndex: number;
  address: string;
  onClose: () => void;
}) {
  const [index, setIndex] = useState(initialIndex);
  const [loaded, setLoaded] = useState<number | null>(null);
  const [failed, setFailed] = useState<number | null>(null);
  const origin = useRef<{ x: number; y: number } | null>(null);
  const image = images[index];

  function move(offset: number) {
    setIndex(current => Math.max(0, Math.min(current + offset, images.length - 1)));
  }

  return (
    <PropertyDialog titleId="viewer-title" onClose={onClose} className="h-dvh max-h-dvh w-full max-w-none">
      <div className="flex h-full flex-col bg-black text-white" onKeyDown={event => {
        if (event.key === "ArrowLeft" || event.key === "ArrowRight") {
          event.preventDefault();
          move(event.key === "ArrowLeft" ? -1 : 1);
        }
      }}>
        <header className="flex items-center justify-between gap-2 p-3">
          <h2 id="viewer-title" className="min-w-0 truncate font-medium">{address}</h2>
          <Button variant="ghost" aria-label="Cerrar visor" className="size-11 shrink-0 p-0 text-white enabled:hover:bg-white/15 focus-visible:outline-white" onClick={onClose}><X /></Button>
        </header>
        <div className="relative grid min-h-0 flex-1 touch-pan-y place-items-center" onTouchStart={event => {
          const first = event.touches[0];
          origin.current = event.touches.length === 1 ? { x: first.clientX, y: first.clientY } : null;
        }} onTouchCancel={() => { origin.current = null; }} onTouchEnd={event => {
          const start = origin.current;
          origin.current = null;
          if (!start) return;
          const end = event.changedTouches[0];
          const dx = end.clientX - start.x;
          if (Math.abs(dx) > 45 && Math.abs(dx) > Math.abs(end.clientY - start.y)) move(dx < 0 ? 1 : -1);
        }}>
          {failed !== image.id && loaded !== image.id && <span role="status" className="absolute text-sm text-white/80">Cargando foto…</span>}
          {failed === image.id && <span role="alert" className="p-4 text-center text-sm text-red-200">No se pudo cargar esta foto. Podés abrir el original.</span>}
          <img key={image.id} src={image.urls.large} loading="lazy" alt={`${address}, foto ${index + 1}`}
            className={`absolute size-full object-contain ${failed === image.id ? "invisible" : ""}`}
            onLoad={() => { setLoaded(image.id); setFailed(null); }} onError={() => setFailed(image.id)} />
        </div>
        <footer className="flex flex-wrap items-center justify-between gap-2 p-3 pb-[max(.75rem,env(safe-area-inset-bottom))]">
          <div className="flex items-center gap-2">
            <Button variant="secondary" className="size-11 p-0 disabled:opacity-35" disabled={!index} aria-label="Foto anterior" onClick={() => move(-1)}><ChevronLeft /></Button>
            <span aria-live="polite" className="text-sm">{index + 1} de {images.length}</span>
            <Button variant="secondary" className="size-11 p-0 disabled:opacity-35" disabled={index === images.length - 1} aria-label="Foto siguiente" onClick={() => move(1)}><ChevronRight /></Button>
          </div>
          <a href={image.urls.original} target="_blank" rel="noopener noreferrer" className="inline-flex min-h-11 items-center gap-2 rounded-xl px-2 text-sm underline focus-visible:outline-white">
            Ver original <ExternalLink size={16} />
          </a>
        </footer>
      </div>
    </PropertyDialog>
  );
}
