"use client";

import { useEffect, useRef, useState, type ChangeEvent } from "react";
import { Images, Upload } from "lucide-react";
import { Button } from "@/components/ui/button";
import { ApiError } from "@/lib/http";
import { uploadPropertyImages } from "@/lib/properties-api";
import { PROPERTY_IMAGE_LIMITS as limits, type PropertyImage } from "@/types/property";

function validate(files: File[], count: number) {
  if (files.length + count > limits.maxPerProperty) {
    return `Elegiste ${files.length} fotos. Quedan ${Math.max(0, limits.maxPerProperty - count)} lugares de ${limits.maxPerProperty} en esta propiedad.`;
  }
  for (const file of files) {
    if (file.size > limits.maxMb * 1024 * 1024) return `«${file.name}» supera los ${limits.maxMb} MB.`;
    if (!file.size) return `«${file.name}» está vacío. Elegí otra foto.`;
    if (file.type && !(limits.allowedTypes as readonly string[]).includes(file.type)) return `«${file.name}» tiene un formato incompatible. Elegí fotos JPG, PNG, WebP o HEIC.`;
  }
  return "";
}

export function PropertyImageUpload({ id, count, busy, onBusy, onImages, onReconcile }: {
  id: number;
  count: number;
  busy: boolean;
  onBusy: (busy: boolean) => void;
  onImages: (images: PropertyImage[]) => void;
  onReconcile: () => Promise<void>;
}) {
  const picker = useRef<HTMLInputElement>(null);
  const abort = useRef<(() => void) | null>(null);
  const active = useRef(false);
  const mounted = useRef(true);
  const [dragging, setDragging] = useState(false);
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");
  const [progress, setProgress] = useState<{ batch: number; total: number; percent: number } | null>(null);
  const full = count >= limits.maxPerProperty;

  function splitBatches(files: File[]) {
    const maxBatchBytes = limits.maxBatchMb * 1024 * 1024;
    const batches: File[][] = [];
    let batch: File[] = [];
    let batchBytes = 0;

    for (const file of files) {
      if (batch.length && (batch.length >= limits.maxPerUpload || batchBytes + file.size > maxBatchBytes)) {
        batches.push(batch);
        batch = [];
        batchBytes = 0;
      }
      batch.push(file);
      batchBytes += file.size;
    }
    if (batch.length) batches.push(batch);
    return batches;
  }

  useEffect(() => {
    mounted.current = true;
    return () => { mounted.current = false; abort.current?.(); };
  }, []);

  async function upload(files: File[]) {
    if (active.current || busy || !files.length) return;
    setNotice("");
    const problem = validate(files, count);
    setError(problem);
    if (problem) return;

    active.current = true;
    onBusy(true);
    const batches = splitBatches(files);
    const total = batches.length;
    let saved = 0;
    let batch = 0;
    try {
      while (saved < files.length && mounted.current) {
        batch++;
        const group = batches[batch - 1];
        setProgress({ batch, total, percent: 0 });
        const task = uploadPropertyImages(id, group, fraction => {
          if (mounted.current) setProgress({ batch, total, percent: Math.round(fraction * 100) });
        });
        abort.current = task.abort;
        const images = await task.promise;
        if (!mounted.current) return;
        onImages(images);
        saved += group.length;
      }
      if (mounted.current) setNotice(saved === 1 ? "Se agregó 1 foto." : `Se agregaron ${saved} fotos.`);
    } catch (cause) {
      if (!mounted.current) return;
      abort.current = null;
      setProgress(null);
      const reason = (cause instanceof ApiError ? cause.message : "No se pudo completar la subida").replace(/\.+$/, "");
      setError(`Tanda ${batch} de ${total}. ${reason}.${saved ? ` Fotos guardadas en tandas anteriores: ${saved}.` : ""}`);
      await onReconcile();
    } finally {
      abort.current = null;
      active.current = false;
      if (mounted.current) {
        setProgress(null);
        onBusy(false);
      }
    }
  }

  function select(event: ChangeEvent<HTMLInputElement>) {
    const files = Array.from(event.target.files ?? []);
    event.target.value = "";
    void upload(files);
  }

  return (
    <div className="space-y-3">
      <input hidden ref={picker} type="file" multiple accept={limits.accept} onChange={select} />
      <Button disabled={busy || full} className="min-h-11 w-full gap-2 disabled:opacity-45 sm:w-auto" onClick={() => picker.current?.click()}><Images size={17} />Elegir fotos</Button>
      <div className={`hidden items-center justify-center gap-3 rounded-2xl border border-dashed p-5 text-sm md:flex ${dragging ? "border-white bg-white/10" : "border-white/20 text-stone-400"}`}
        onDragOver={event => { event.preventDefault(); if (!busy && !full) setDragging(true); }}
        onDragLeave={() => setDragging(false)} onDrop={event => {
          event.preventDefault();
          setDragging(false);
          void upload(Array.from(event.dataTransfer.files));
        }}>
        <Upload size={20} /> Arrastrá las fotos acá
      </div>
      <p className="text-xs leading-5 text-stone-400">{full ? `Llegaste al máximo de ${limits.maxPerProperty} fotos.` :
        `JPG, PNG, WebP o HEIC · Hasta ${limits.maxMb} MB por foto · Tandas de ${limits.maxPerUpload}`}</p>
      {progress && <div className="space-y-2 rounded-xl bg-black/25 p-3">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <span role="status" className="text-sm">Tanda {progress.batch} de {progress.total} · {progress.percent === 100 ? "Procesando fotos…" : `${progress.percent}%`}</span>
          {progress.percent < 100 && <Button variant="secondary" onClick={() => abort.current?.()}>Cancelar subida</Button>}
        </div>
        <progress className="block h-2 w-full accent-white" aria-label="Progreso de la tanda" max={100} value={progress.percent} />
      </div>}
      {error && <p role="alert" className="break-words text-sm text-red-300">{error}</p>}
      {notice && <p role="status" className="text-sm text-stone-300">{notice}</p>}
    </div>
  );
}
