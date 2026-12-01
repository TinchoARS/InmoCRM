import { useLayoutEffect, useRef } from "react";
import { Sparkles } from "lucide-react";
import { AssistantActionCard } from "@/components/assistant/assistant-action-card";
import { AssistantText } from "@/components/assistant/assistant-text";
import { Button } from "@/components/ui/button";
import type { AssistantMessage } from "@/types/assistant";

const suggestions = [
  "¿Qué visitas tengo hoy?",
  "Propiedades en venta de 3 dormitorios",
  "Propuestas pendientes",
  "Cargar un cliente nuevo"
];

export function AssistantMessageBubble({ message, busy, processingAction, onResolve }: {
  message: AssistantMessage;
  busy: boolean;
  processingAction: number | null;
  onResolve: (ids: number[], confirm: boolean) => void;
}) {
  if (message.role === "user") {
    return (
      <div className="flex justify-end">
        <p className="max-w-[85%] whitespace-pre-wrap break-words rounded-2xl rounded-br-sm bg-brand px-4 py-3 text-sm text-white [overflow-wrap:anywhere]">
          <span className="sr-only">Vos: </span>{message.content}
        </p>
      </div>
    );
  }

  const pendingIds = message.actions.filter((action) => action.status === "pending").map((action) => action.id);

  return (
    <div className="w-fit min-w-0 max-w-[95%] space-y-2 sm:max-w-[85%]">
      <div className="rounded-2xl rounded-bl-sm border border-line bg-surface px-4 py-3 text-sm shadow-soft">
        <span className="sr-only">Asistente: </span>
        <AssistantText text={message.content} />
      </div>
      {message.actions.length > 0 && (
        <ul aria-label="Acciones propuestas" className="space-y-2">
          {message.actions.map((action) => (
            <AssistantActionCard key={action.id} action={action} disabled={busy} processing={processingAction === action.id}
              onResolve={(id, confirm) => onResolve([id], confirm)} />
          ))}
        </ul>
      )}
      {pendingIds.length > 1 && (
        <Button type="button" variant="secondary" disabled={busy} onClick={() => onResolve(pendingIds, true)}>
          Confirmar todas
        </Button>
      )}
    </div>
  );
}

export function AssistantMessageList({ messages, thinking, showSuggestions, busy, processingAction, onResolve, onSuggestion }: {
  messages: AssistantMessage[];
  thinking: boolean;
  showSuggestions: boolean;
  busy: boolean;
  processingAction: number | null;
  onResolve: (ids: number[], confirm: boolean) => void;
  onSuggestion: (suggestion: string) => void;
}) {
  const scrollRef = useRef<HTMLDivElement>(null);
  const lastMessageId = messages.at(-1)?.id;

  useLayoutEffect(() => {
    const scroller = scrollRef.current;
    if (scroller) scroller.scrollTop = scroller.scrollHeight;
  }, [lastMessageId, thinking]);

  return (
    <div ref={scrollRef} className="min-h-0 flex-1 overflow-y-auto overscroll-contain px-3 py-4 sm:px-5 sm:py-6">
      {showSuggestions && (
        <div className="mx-auto flex min-h-full max-w-lg flex-col items-center justify-center text-center">
          <span className="mb-3 grid size-12 place-items-center rounded-2xl bg-brand-soft text-brand-strong"><Sparkles size={24} aria-hidden="true" /></span>
          <h2 className="font-display text-2xl sm:text-3xl">¿En qué te puedo ayudar?</h2>
          <div className="mt-4 flex flex-wrap justify-center gap-2">
            {suggestions.map((suggestion) => (
              <Button key={suggestion} type="button" variant="secondary" className="max-w-full rounded-full px-3" onClick={() => onSuggestion(suggestion)}>
                {suggestion}
              </Button>
            ))}
          </div>
        </div>
      )}
      <div role="log" aria-live="polite" aria-label="Mensajes" className="mx-auto max-w-3xl space-y-4">
        {messages.map((message) => (
          <AssistantMessageBubble key={message.id} message={message} busy={busy} processingAction={processingAction} onResolve={onResolve} />
        ))}
        {thinking && (
          <p className="flex w-fit max-w-full items-center gap-2 rounded-2xl rounded-bl-sm border border-line bg-surface px-4 py-3 text-sm text-secondary">
            <Sparkles size={16} aria-hidden="true" className="shrink-0 text-brand motion-safe:animate-pulse" /> Pensando...
          </p>
        )}
      </div>
    </div>
  );
}
