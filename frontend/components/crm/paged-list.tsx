import type { ReactNode } from "react";
import { Button } from "@/components/ui/button";
import type { useCrmPages } from "./use-crm-pages";

export function LoadError({ message, onRetry }: { message: string; onRetry: () => void }) {
  return <div className="grid gap-2 rounded-2xl border border-white/10 p-3">
    <p role="alert" className="break-words text-sm text-red-300">{message}</p>
    <Button type="button" variant="secondary" className="min-h-11 justify-self-start" onClick={onRetry}>Reintentar</Button>
  </div>;
}

export function PagedList<T extends { id: number }>({ data, empty, renderItems }: {
  data: ReturnType<typeof useCrmPages<T>>;
  empty: string;
  renderItems: (items: T[]) => ReactNode;
}) {
  return <div className="grid min-w-0 gap-2">
    {data.error && <LoadError message={data.error} onRetry={data.loadMore} />}
    {!data.result && data.loading && <p role="status" className="text-sm text-stone-300">Cargando…</p>}
    {data.result?.items.length === 0 && !data.loading && !data.error && <p role="status" className="text-sm text-stone-300">{empty}</p>}
    {data.result && renderItems(data.result.items)}
    {data.hasMore && !data.error && <Button type="button" variant="secondary" className="min-h-11 justify-self-center"
      disabled={data.loading} onClick={data.loadMore}>{data.loading ? "Cargando…" : "Cargar más"}</Button>}
  </div>;
}
