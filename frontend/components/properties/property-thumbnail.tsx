"use client";

import { useState } from "react";
import { ImageOff } from "lucide-react";

/** `srcSet`/`sizes` opcionales: el navegador elige la variante según el ancho real de la celda. */
export function PropertyThumbnail({ src, alt, srcSet, sizes }: { src: string; alt: string; srcSet?: string; sizes?: string }) {
  const [failed, setFailed] = useState(false);
  if (failed) {
    return (
      <span className="flex size-full items-center justify-center gap-2 text-xs text-stone-400">
        <ImageOff size={16} />Foto no disponible
      </span>
    );
  }
  return <img src={src} srcSet={srcSet} sizes={sizes} alt={alt} loading="lazy" className="size-full object-cover" onError={() => setFailed(true)} />;
}
