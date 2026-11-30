"use client";

import { useState, type ReactNode } from "react";
import { ImageOff } from "lucide-react";

/** `srcSet`/`sizes` opcionales: el navegador elige la variante según el ancho real de la celda. */
export function PropertyThumbnail({ src, alt, srcSet, sizes, fallback }: { src?: string; alt: string; srcSet?: string; sizes?: string; fallback?: ReactNode }) {
  const [failed, setFailed] = useState(false);
  if (!src || failed) {
    return fallback ?? (
      <span className="flex size-full items-center justify-center gap-2 text-xs text-subtle">
        <ImageOff size={16} />Foto no disponible
      </span>
    );
  }
  return <img src={src} srcSet={srcSet} sizes={sizes} alt={alt} loading="lazy" className="size-full object-cover" onError={() => setFailed(true)} />;
}
