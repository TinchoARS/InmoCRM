import { useState } from "react";
import { Trash2 } from "lucide-react";
import { Button } from "@/components/ui/button";
import { cn } from "@/lib/utils";
import type { AssistantConversationSummary } from "@/types/assistant";

const relativeFormat = new Intl.RelativeTimeFormat("es-AR", { numeric: "auto", style: "short" });

function relativeDate(date: string) {
  const minutes = Math.max(0, Math.floor((Date.now() - new Date(date).getTime()) / 60_000));
  if (minutes < 1) return "Ahora";
  if (minutes < 60) return relativeFormat.format(-minutes, "minute");
  if (minutes < 1440) return relativeFormat.format(-Math.floor(minutes / 60), "hour");
  if (minutes < 43_200) return relativeFormat.format(-Math.floor(minutes / 1440), "day");
  if (minutes < 525_600) return relativeFormat.format(-Math.floor(minutes / 43_200), "month");
  return relativeFormat.format(-Math.floor(minutes / 525_600), "year");
}

export function AssistantConversationList({ conversations, selectedId, loading, busy, deletingId, error, deleteError, onRetry, onSelect, onDelete }: {
  conversations: AssistantConversationSummary[];
  selectedId: number | null;
  loading: boolean;
  busy: boolean;
  deletingId: number | null;
  error: string;
  deleteError: string;
  onRetry: () => void;
  onSelect: (id: number) => void;
  onDelete: (id: number) => Promise<boolean>;
}) {
  const [confirmId, setConfirmId] = useState<number | null>(null);

  return (
    <div className="min-h-0 flex-1 overflow-y-auto overscroll-contain p-2 sm:p-3">
      {deleteError && <p role="alert" className="mb-2 break-words rounded-xl bg-danger-soft p-2.5 text-sm text-danger">{deleteError}</p>}
      {loading && <p role="status" className="px-2 py-3 text-sm text-subtle">Cargando conversaciones…</p>}
      {error && (
        <div className="space-y-2 px-2 py-3">
          <p role="alert" className="break-words text-sm text-danger">{error}</p>
          <Button type="button" variant="secondary" onClick={onRetry}>Reintentar</Button>
        </div>
      )}
      {!loading && !error && !conversations.length && <p className="px-2 py-3 text-sm text-subtle">Todavía no tenés conversaciones.</p>}
      <ul className="space-y-1">
        {conversations.map((conversation) => (
          <li key={conversation.id} className={cn("min-w-0 rounded-xl", selectedId === conversation.id && "bg-brand-soft")}>
            <div className="flex min-w-0 items-center gap-1 p-1">
              <Button type="button" variant="ghost" disabled={busy} aria-current={selectedId === conversation.id ? "true" : undefined}
                className="min-w-0 flex-1 flex-col items-start gap-0.5 px-2 py-1.5 text-left" onClick={() => {
                  setConfirmId(null);
                  onSelect(conversation.id);
                }}>
                <span className="w-full truncate" title={conversation.title}>{conversation.title}</span>
                <time dateTime={conversation.updated_at} className="text-xs font-normal text-subtle">{relativeDate(conversation.updated_at)}</time>
              </Button>
              <Button type="button" variant="ghost" disabled={busy || loading} className="size-11 shrink-0 p-0 text-danger"
                aria-label={`Borrar conversación: ${conversation.title}`} aria-expanded={confirmId === conversation.id}
                onClick={() => setConfirmId(confirmId === conversation.id ? null : conversation.id)}>
                <Trash2 size={17} aria-hidden="true" />
              </Button>
            </div>
            {confirmId === conversation.id && (
              <div className="space-y-2 px-2 pb-2">
                <p className="text-sm text-copy">¿Borrar esta conversación?</p>
                <div className="flex flex-wrap gap-1.5">
                  <Button type="button" disabled={busy || loading} className="bg-danger px-2.5 enabled:hover:bg-danger/90" onClick={async () => {
                    if (await onDelete(conversation.id)) setConfirmId(null);
                  }}>{deletingId === conversation.id ? "Borrando…" : "Borrar"}</Button>
                  <Button type="button" variant="secondary" disabled={busy} className="px-2.5" onClick={() => setConfirmId(null)}>Volver</Button>
                </div>
              </div>
            )}
          </li>
        ))}
      </ul>
    </div>
  );
}
